from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
import logging
import sys
import time

from actions import *
from pathlib import Path
import os

time_limited_modal_selector = "div[data-testid='time-limited-start-session-modal']"

# Basic logging; will be updated after parsing CLI flags
logging.basicConfig(format='%(levelname)s: %(message)s', level=logging.INFO)


def parse_args() -> dict:
    result = {
        "path": "",
        "images": True,
        "verbose": False,
        "stream": True,
        "out": None,
        "out_mode": "overwrite",
        "fsync": False,
        "keep_browser": True,
    }
    # iterate with index so we can support flags that take values like --out <file>
    i = 1
    while i < len(sys.argv):
        arg = sys.argv[i]
        if arg == "--no-images":
            result["images"] = False
            i += 1
        elif arg == "--no-stream":
            result["stream"] = False
            i += 1
        elif arg == "--stream":
            result["stream"] = True
            i += 1
        elif arg == "--verbose" or arg == "-v":
            result["verbose"] = True
            i += 1
        elif arg == "--out" or arg == "-o":
            # support both "--out <file>" and "--out=<file>"
            if (i + 1) < len(sys.argv):
                result["out"] = sys.argv[i + 1]
                i += 2
            else:
                # no file specified after --out
                result["out"] = None
                i += 1
        elif arg.startswith("--out="):
            result["out"] = arg.split("=", 1)[1]
            i += 1
        elif arg == "--out-mode" or arg.startswith("--out-mode="):
            # support: --out-mode append|overwrite or --out-mode=append
            if arg.startswith("--out-mode="):
                mode = arg.split("=", 1)[1]
                result["out_mode"] = mode
                i += 1
            else:
                if (i + 1) < len(sys.argv):
                    result["out_mode"] = sys.argv[i + 1]
                    i += 2
                else:
                    i += 1
        elif arg == "--fsync":
            result["fsync"] = True
            i += 1
        elif arg == "--keep-browser" or arg == "--keep-open" or arg == "--no-quit" or arg == "-k":
            result["keep_browser"] = True
            i += 1
        elif arg == "--no-keep-browser" or arg == "--close-browser" or arg == "--quit" or arg == "--close" or arg == "--no-keep":
            result["keep_browser"] = False
            i += 1
        elif arg == "--help":
            instr = """
--help - get instructions
--no-images - flag to not save images from test
--verbose - enable debug logging output
--stream - enable streaming output (print each question as it's fetched)
--no-stream - disable streaming output, return aggregated result at the end
--out <file> or --out=<file> or -o <file> - write aggregated results to a file (useful with --no-stream)
--out-mode <append|overwrite> - whether to append or overwrite the output file (default overwrite)
                --fsync - call os.fsync() after every write for durability (slower)
                --keep-browser - keep browser open after fetch (don't call driver.quit()). Use -k as alias

Usage examples:
1. classtime_hack --no-images <url>
2. classtime_hack
3. classtime_hack <url>

            """
            print(instr)
            return None
        else:
            # anything else we treat as the path (url)
            if not result["path"]:
                result["path"] = arg
            i += 1

    return result
            

ARGS = parse_args()

# Configure basic logging after parse_args so --verbose takes effect
if ARGS is not None and ARGS.get('verbose'):
    logging.getLogger().setLevel(logging.DEBUG)
    logging.debug('Verbose logging enabled')
else:
    logging.getLogger().setLevel(logging.INFO)

# If stream is enabled but out is provided, we still support writing out; no warning required




def get_browser_options() -> webdriver.ChromeOptions :
    options = webdriver.ChromeOptions()
    # options.add_argument("--headless")
    options.add_argument("--log-level=3")

    return options


def hide_time_limited_modal(driver, timeout: int = 5):
    """Attempt to hide the time-limited start-session modal if present.

    Uses JavaScript to set `display: none` and stores previous display value
    in a data attribute so it can be restored later.
    """

    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, time_limited_modal_selector))
        )
    except TimeoutException as e:
        logging.debug(f"Timed out waiting for modal presence: {e}")
        return "ERROR: Ensure link is correct (time-limited modal not found)."
    except WebDriverException as e:
        logging.error(f"WebDriver error while waiting for modal: {e}")
        return "ERROR: Unable to contact the browser/driver."
    
    ### get inputfield and pass the name (broad selector targets the parent div)
    time_limited_modal = driver.find_element(By.CSS_SELECTOR, time_limited_modal_selector)
    # Backup current display of the modal's parent and hide the parent element
    driver.execute_script(
        "const p = arguments[0].parentElement; if (p) { p.dataset._display_backup = p.style.display || ''; p.style.display = 'none'; }",
        time_limited_modal,
    )


def show_time_limited_modal(driver):
    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, time_limited_modal_selector))
        )
    except TimeoutException as e:
        logging.debug(f"Timed out waiting for modal presence: {e}")
        return "ERROR: Ensure link is correct (time-limited modal not found)."
    except WebDriverException as e:
        logging.error(f"WebDriver error while waiting for modal (show): {e}")
        return "ERROR: Unable to contact the browser/driver."
    
    ### get inputfield and pass the name (broad selector targets the parent div)
    time_limited_modal = driver.find_element(By.CSS_SELECTOR, time_limited_modal_selector)
    # Restore the parent element's previous display value (or empty) and remove backup
    driver.execute_script(
        "const p = arguments[0].parentElement; if (p) { p.style.display = p.dataset._display_backup || ''; delete p.dataset._display_backup; }",
        time_limited_modal,
    )
    #print("Restored time-limited modal: ", time_limited_modal)


def get_questions(url):
    name = input("Enter the name, with which you will be taking test(it won't start the test, but teacher will see, that you joined): ")
    # prepare optional output file for streaming writes
    out_handle = None
    wrote_chunks = False
    out_path = ARGS.get("out") if ARGS else None
    out_mode = ARGS.get("out_mode") if ARGS else "overwrite"
    do_fsync = ARGS.get("fsync") if ARGS else False
    if out_path:
        try:
            p = Path(out_path).resolve()
            if p.parent and not p.parent.exists():
                p.parent.mkdir(parents=True, exist_ok=True)
            open_mode = "a" if out_mode == "append" else "w"
            out_handle = open(p, open_mode, encoding="utf-8")
            logging.debug(f"Opened output file: {p} (mode={open_mode})")
        except Exception as e:
            logging.error(f"Failed to open output file '{out_path}' for writing: {e}")
            out_handle = None

    try:
        driver = webdriver.Chrome(options=get_browser_options())
    except WebDriverException as e:
        logging.error(f"Unable to start Chrome driver: {e}")
        return "ERROR: Could not start browser; check your Chrome/driver installation.", False, None
    keep_browser = ARGS.get("keep_browser") if ARGS else False
    driver_ref_return = None
    try:
        driver.get(url)
    except WebDriverException as e:
        logging.error(f"Unable to load URL '{url}': {e}")
        if not keep_browser:
            try:
                driver.quit()
            except Exception:
                pass
        return f"ERROR: Unable to load URL: {url}", False, (driver if keep_browser else None)
    

    ### see if inputfield for name is on the page (broad selector)
    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'div[data-testid="student-name-input"] input'))
        )
    except TimeoutException as e:
        logging.error(f"Timed out waiting for name input: {e}")
        if not keep_browser:
            try:
                driver.quit()
            except Exception:
                pass
        return "ERROR: Ensure link is correct (name input not found).", False, (driver if keep_browser else None)
    except WebDriverException as e:
        logging.error(f"WebDriver error while waiting for name input: {e}")
        if not keep_browser:
            try:
                driver.quit()
            except Exception:
                pass
        return "ERROR: Unable to interact with browser.", False, (driver if keep_browser else None)
    
    ### get inputfield and pass the name (broad selector targets the parent div)
    name_field = driver.find_element(By.CSS_SELECTOR, 'div[data-testid="student-name-input"] input')
    name_field.send_keys(name) # for less suspicion

    print("\n\nFetching questions, it may take a while \n\n")

    ### see if 'Join' button is on the page
    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'button[data-testid="student-join-button"]'))
        )
    except TimeoutException as e:
        logging.error(f"Timed out waiting for join button: {e}")
        if not keep_browser:
            try:
                driver.quit()
            except Exception:
                pass
        return "ERROR: Ensure link is correct (join button not found).", False, (driver if keep_browser else None)
    except WebDriverException as e:
        logging.error(f"WebDriver error while waiting for join button: {e}")
        if not keep_browser:
            try:
                driver.quit()
            except Exception:
                pass
        return "ERROR: Unable to interact with browser.", False, (driver if keep_browser else None)
    
    ### get inputfield and click it
    join_button = driver.find_element(By.CSS_SELECTOR, 'button[data-testid="student-join-button"]')
    join_button.click()
    

    ############################ FETCHING DATA ##############################
    count = 0
    result = ""
    image_count = 0

    try:
        hide_time_limited_modal(driver)
    except Exception as e:
        logging.debug(f"Failed to hide time-limited modal (continuing): {e}")


    try:
        while True:
            count += 1
            # Build the chunk for this question and print it immediately
            question_chunk = ""
            if count == 1:
                question_chunk += "\n\n\n------------------------------------------\n\n"

            ### Add question title if possible
            question_chunk += get_title(driver, count)
        
        
       
            if count == 5: 
                test=True
        
            ## get additional info
            additional_info = get_additional_info(driver)
            if additional_info[1]:
                question_chunk += additional_info[0]

            ### try to find table; function returns tuple[str, bool] - (result, found_or_not)
            table = get_table_contents(driver, count)
            if table[1]:
                ### add table contents
                question_chunk += table[0]
            else:
                ### Add answer options to result if possible
                answer_options = get_options(driver, count)
                question_chunk += answer_options
                                                

            ### fetch image if user requests
            if ARGS["images"]:
                saved = fetch_image(driver, count)
                if saved:
                    image_count += 1
                    # notify user in the question section about saved photo
                    question_chunk += f"  [Image saved: {saved}]\n"


            question_chunk += "\n\n------------------------------------------\n\n"

            # Append the chunk to final result
            result += question_chunk
            # print to stdout if streaming is enabled
            if ARGS and ARGS.get("stream"):
                print(question_chunk, flush=True)
            # also write the chunk to file, if output handle is provided
            if out_handle:
                try:
                    out_handle.write(question_chunk)
                    out_handle.flush()
                    if do_fsync:
                        os.fsync(out_handle.fileno())
                    wrote_chunks = True
                except Exception as e:
                    logging.error(f"Failed to write chunk to output file '{out_path}': {e}")
                    # disable further writing attempts
                    try:
                        out_handle.close()
                    except Exception:
                        pass
                    out_handle = None



            ### Go to next question if possible
            if not go_to_next_question(driver):
                break
    except Exception as e:
        logging.error(f"Unexpected error while fetching questions (terminating early): {e}")
    finally:
        try:
            show_time_limited_modal(driver)
        except Exception as e:
            logging.debug(f"Failed to restore modal; continuing cleanup: {e}")
        if not keep_browser:
            try:
                driver.quit()
            except Exception:
                pass
        else:
            logging.info("Keeping browser open (you can close it manually).")
        # close file handle if opened
        if out_handle:
            try:
                out_handle.close()
            except Exception:
                pass


    # summary about saved images
    if ARGS["images"]:
        try:
            images_folder = get_images_dir()
        except Exception:
            images_folder = "images"
        summary = f"\nImages saved: {image_count} to folder: {images_folder}\n"
        result += summary
        print(summary, flush=True)

    # driver has already been quit in finally block; we still attempt to show modal if driver is open

    return result, wrote_chunks, (driver if keep_browser else None)


def main():
    try:

        if ARGS == None:
            return None # exit
        # clear images folder on every program start
        try:
            clear_images_dir()
        except Exception:
            pass
        if ARGS["path"] == "":
            ARGS["path"] = input("Provide a link to 'Classtime' test: ")
            
        # get_questions now prints each question as it's fetched; print returned error if any
        res, wrote_chunks, driver = get_questions(ARGS["path"]) 
        if isinstance(res, str) and res.startswith('ERROR'):
            logging.error(res)
        else:
            # Write aggregated result to file if --out is set and we didn't already write chunks while streaming
            out_path = ARGS.get("out")
            if out_path and isinstance(res, str) and res and not wrote_chunks:
                try:
                    p = Path(out_path).resolve()
                    if p.parent and not p.parent.exists():
                        p.parent.mkdir(parents=True, exist_ok=True)
                    open_mode = "a" if ARGS.get("out_mode") == "append" else "w"
                    with open(p, open_mode, encoding="utf-8") as f:
                        f.write(res)
                    logging.info(f"Wrote aggregated result to: {p}")
                except Exception as e:
                    logging.error(f"Failed to write aggregated result to '{out_path}': {e}")
                    # fallback to printing if writing fails
                    if not ARGS.get("stream"):
                        print(res)
            # If streaming is disabled and no output path was provided, print aggregated result now
            elif not ARGS.get("stream") and isinstance(res, str) and res:
                print(res)
    
    except Exception as e:
        logging.exception("UNEXPECTED ERROR OCCURED!")

    # If we kept the browser open and we have a driver instance, wait for the user to quit
    if ARGS and ARGS.get("keep_browser") and 'driver' in locals() and driver:
        print("Now complete the task manually in browser. Have a nice day!")
        while(input("Press 'q' to quit: ") != 'q'):
            pass
        try:
            driver.quit()
        except Exception as e:
            logging.debug(f"Failed to close kept browser: {e}")


if __name__ == "__main__":
    main()