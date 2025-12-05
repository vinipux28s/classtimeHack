from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import sys
import time

from time_modal_selector import get_time_modal_selector

from actions import *

time_limited_modal_selector = "div[data-testid='time-limited-start-session-modal']"


def parse_args() -> dict:
    result = {
        "path": "",
        "images": False,
    }

    for arg in sys.argv[1:]:
        if arg == "--images": result["images"] = True
        elif arg == "--help": 
            instr = """
                --help - get instructions
                --images - save images from test
                
                Usage examples:
                1. classtime_hack --images <url>
                2. classtime_hack
                3. classtime_hack <url>

            """
            print(instr)
            return None
        else: result["path"] = arg

    return result
            

ARGS = parse_args()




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
    # JS returns true when it found and hid the element, false otherwise

    """global time_limited_modal_selector
    if time_limited_modal_selector is None:
        time_limited_modal_selector = get_time_modal_selector(driver)"""

    """script = (
        f"const el = document.querySelector('{time_limited_modal_selector}');"
        "if (!el) return false; el.dataset._display_backup = el.style.display || ''; el.style.display = 'none'; return true;"
    )"""

    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, time_limited_modal_selector))
        )

    except Exception as e:
        print(e)
        return "ERROR: Ensure link is correct."
    
    ### get inputfield and pass the name (broad selector targets the parent div)
    time_limited_modal = driver.find_element(By.CSS_SELECTOR, time_limited_modal_selector)
    # Backup current display of the modal's parent and hide the parent element
    driver.execute_script(
        "const p = arguments[0].parentElement; if (p) { p.dataset._display_backup = p.style.display || ''; p.style.display = 'none'; }",
        time_limited_modal,
    )
    #print("Hid time-limited modal: ", time_limited_modal)

    """end = time.time() + timeout
    while time.time() < end:
        try:
            result = driver.execute_script(script)
            if result:
                return
        except Exception:
            # ignore transient driver/script errors and retry until timeout
            pass

        time.sleep(0.2)
    # If we exit loop without hiding, attempt one last time (best-effort)
    try:
        driver.execute_script(script)
    except Exception:
        pass"""


def show_time_limited_modal(driver):
    """Restore the time-limited modal's display value if we hid it earlier."""
    """global time_limited_modal_selector
    if time_limited_modal_selector is None:
        time_limited_modal_selector = get_time_modal_selector(driver)"""
    """script = (
        f"const el = document.querySelector('{time_limited_modal_selector}');"
        "if (el) { el.style.display = el.dataset._display_backup || ''; delete el.dataset._display_backup; }"
    )
    try:
        driver.execute_script(script)
    except Exception:
        pass"""
    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, time_limited_modal_selector))
        )

    except Exception as e:
        print(e)
        return "ERROR: Ensure link is correct."
    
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
    driver = webdriver.Chrome(options=get_browser_options())
    driver.get(url)
    

    ### see if inputfield for name is on the page (broad selector)
    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'div[data-testid="student-name-input"] input'))
        )

    except Exception as e:
        print(e)
        return "ERROR: Ensure link is correct."
    
    ### get inputfield and pass the name (broad selector targets the parent div)
    name_field = driver.find_element(By.CSS_SELECTOR, 'div[data-testid="student-name-input"] input')
    name_field.send_keys(name) # for less suspicion

    print("\n\nFetching questions, it may take a while \n\n")

    ### see if 'Join' button is on the page
    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'button[data-testid="student-join-button"]'))
        )

    except Exception as e:
        print(e)
        return "ERROR: Ensure link is correct."
    
    ### get inputfield and click it
    join_button = driver.find_element(By.CSS_SELECTOR, 'button[data-testid="student-join-button"]')
    join_button.click()
    

    ############################ FETCHING DATA ##############################
    count = 0
    result = ""
    image_count = 0

    try:
        hide_time_limited_modal(driver)
    except Exception:
        pass


    while True:
        count+=1

        if count==1: result += "\n\n\n------------------------------------------\n\n"
        
        ### Add question title if possible
        result += get_title(driver, count)
        
        
       
        if count == 5: 
            test=True
        
        ## get additional info
        additional_info = get_additional_info(driver)
        if additional_info[1]: result+=additional_info[0]

        ### try to find table; function returns tuple[str, bool] - (result, found_or_not)
        table = get_table_contents(driver, count)
        if table[1]:
            ### add table contents
            result += table[0]
        else:
            ### Add answer options to result if possible
            answer_options = get_options(driver, count)
            result += answer_options
                                                

        ### fetch image if user requests
        if ARGS["images"]:
            saved = fetch_image(driver, count)
            if saved:
                image_count += 1
                # notify user in the question section about saved photo
                result += f"  [Image saved: {saved}]\n"


        result += "\n\n------------------------------------------\n\n"



        ### Go to next question if possible
        if not go_to_next_question(driver): break


    # summary about saved images
    if ARGS["images"]:
        try:
            images_folder = get_images_dir()
        except Exception:
            images_folder = "images"

        result += f"\nImages saved: {image_count} to folder: {images_folder}\n"

    # restore modal visibility (we hid it at start)
    try:
        show_time_limited_modal(driver)
    except Exception:
        pass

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
            
        print(get_questions(ARGS["path"]))
    
    except:
        print("UNEXPECTED ERROR OCCURED!")


if __name__ == "__main__":
    main()
    print("Now complete the task manually in browser. Have a nice day!")
    while(input("Press 'q' to quit: ") != 'q'):
        pass