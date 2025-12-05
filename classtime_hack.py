from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import sys

from actions import *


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


def get_questions(url):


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
    name_field.send_keys(input("Enter the name, with which you will be taking test(it won't start the test, but teacher will see, that you joined): ")) # for less suspicion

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