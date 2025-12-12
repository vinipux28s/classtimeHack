from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
import logging
import sys
import time

from actions import *

time_limited_modal_selector = "div[data-testid='time-limited-start-session-modal']"

# Basic logging; will be updated after parsing CLI flags
logging.basicConfig(format='%(levelname)s: %(message)s', level=logging.INFO)


def parse_args() -> dict:
    result = {
        "path": "",
        "images": True,
        "verbose": False,
        "stream": True,
    }

    for arg in sys.argv[1:]:
        if arg == "--no-images": result["images"] = False
        elif arg == "--no-stream": result["stream"] = False
        elif arg == "--stream": result["stream"] = True
        elif arg == "--verbose": result["verbose"] = True
        elif arg == "--help": 
            instr = """
                --help - get instructions
                --no-images - flag to not save images from test
                --verbose - enable debug logging output
                --stream - enable streaming output (print each question as it's fetched)
                --no-stream - disable streaming output, return aggregated result at the end
                
                Usage examples:
                1. classtime_hack --no-images <url>
                2. classtime_hack
                3. classtime_hack <url>

            """
            print(instr)
            return None
        else: result["path"] = arg

    return result
            

ARGS = parse_args()

# Configure basic logging after parse_args so --verbose takes effect
if ARGS is not None and ARGS.get('verbose'):
    logging.getLogger().setLevel(logging.DEBUG)
    logging.debug('Verbose logging enabled')
else:
    logging.getLogger().setLevel(logging.INFO)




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
    try:
        driver = webdriver.Chrome(options=get_browser_options())
    except WebDriverException as e:
        logging.error(f"Unable to start Chrome driver: {e}")
        return "ERROR: Could not start browser; check your Chrome/driver installation."
    try:
        driver.get(url)
    except WebDriverException as e:
        logging.error(f"Unable to load URL '{url}': {e}")
        driver.quit()
        return f"ERROR: Unable to load URL: {url}"
    

    ### see if inputfield for name is on the page (broad selector)
    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'div[data-testid="student-name-input"] input'))
        )
    except TimeoutException as e:
        logging.error(f"Timed out waiting for name input: {e}")
        driver.quit()
        return "ERROR: Ensure link is correct (name input not found)."
    except WebDriverException as e:
        logging.error(f"WebDriver error while waiting for name input: {e}")
        driver.quit()
        return "ERROR: Unable to interact with browser."
    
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
        driver.quit()
        return "ERROR: Ensure link is correct (join button not found)."
    except WebDriverException as e:
        logging.error(f"WebDriver error while waiting for join button: {e}")
        driver.quit()
        return "ERROR: Unable to interact with browser."
    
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

            # Append the chunk to final result and print it immediately if streaming is enabled
            result += question_chunk
            if ARGS and ARGS.get("stream"):
                print(question_chunk, flush=True)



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
        try:
            driver.quit()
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

    return result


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
        res = get_questions(ARGS["path"]) 
        if isinstance(res, str) and res.startswith('ERROR'):
            logging.error(res)
        elif not ARGS.get("stream"):
            # If streaming is disabled, print aggregated result now
            if isinstance(res, str) and res:
                print(res)
    
    except Exception as e:
        logging.exception("UNEXPECTED ERROR OCCURED!")


if __name__ == "__main__":
    main()
    print("Now complete the task manually in browser. Have a nice day!")
    while(input("Press 'q' to quit: ") != 'q'):
        pass