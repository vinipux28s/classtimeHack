from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import (
    TimeoutException,
    NoSuchElementException,
    WebDriverException,
    ElementNotInteractableException,
    ElementClickInterceptedException,
)
import logging

# actions.py will use logging set by main script; don't set basicConfig here
import os, sys
from pathlib import Path
from tabulate import tabulate
from bs4 import BeautifulSoup as bs
import shutil




### Add question title if possible
def get_title(driver: webdriver.Chrome, count) -> str:
    result = ''
    try:
        WebDriverWait(driver, 5).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'h2[data-testid="student-session-question-title"]'))
        )

        ### get question on the current page
        title = driver.find_element(By.CSS_SELECTOR, 'h2[data-testid="student-session-question-title"]').get_attribute("innerHTML")
        # try to fetch question-specific points and append
        try:
            WebDriverWait(driver, 0.5).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'p[data-testid="points-item"]'))
            )
            points_el = driver.find_element(By.CSS_SELECTOR, 'p[data-testid="points-item"]')
            points_val = points_el.get_attribute("innerText").strip()
            if points_val:
                title = f"{title} ({points_val} pts)"
        except (TimeoutException, NoSuchElementException) as e:
            # pass silently if points aren't present
            logging.debug(f"No per-question points found for question #{count}: {e}")
            pass

        result += f'{count}. {title}\n'

    except (TimeoutException, NoSuchElementException) as e:
        logging.warning(f"Couldn't fetch title of question #{count}: {e}")


    return result



### Add answer options to result if possible
def get_options(driver:webdriver.Chrome, count) -> str:

    result = ''

    try:
        WebDriverWait(driver, 1).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'div[data-testid="questions-answers-list"] span[data-text="true"]'))
        )

        answer_options = driver.find_elements(By.CSS_SELECTOR, 'div[data-testid="questions-answers-list"] span[data-text="true"]')


        alphabet = "abcdefghijklmnopqrstuvwxyz"
        for i in range(len(answer_options)):
            result += f'     {alphabet[i%27]}) {answer_options[i].get_attribute("innerHTML")}\n'

    except (TimeoutException, NoSuchElementException) as e:
        logging.debug(f"No answer options found for question #{count}: {e}")
        return "      No answer options\n"

    return result



### Go to next question if possible
def go_to_next_question(driver: webdriver.Chrome) -> bool:
    try:
        # Wait for the next button to be clickable so we avoid ElementNotInteractable
        WebDriverWait(driver, 1).until(
            EC.element_to_be_clickable((By.CSS_SELECTOR, 'button[data-testid="student-next-question-button"]'))
        )
        next_question_button = driver.find_element(By.CSS_SELECTOR, 'button[data-testid="student-next-question-button"]')
        try:
            # Try to trigger next via keyboard space (less intrusive in some UIs)
            next_question_button.send_keys(Keys.SPACE)
        except (ElementNotInteractableException, ElementClickInterceptedException, WebDriverException) as e:
            logging.debug(f"send_keys failed on next button, trying JS click fallback: {e}")
            try:
                driver.execute_script('arguments[0].click();', next_question_button)
            except Exception as e2:
                logging.debug(f"JS click fallback also failed: {e2}")
                return False
    except (TimeoutException, NoSuchElementException, ElementNotInteractableException, ElementClickInterceptedException) as e:
        logging.debug(f"Next question button not found/clickable: {e}")
        return False
    
    return True





def get_executable_path():
    if getattr(sys, 'frozen', False):  # Check if the program is bundled into an executable
        # Get the path to the executable
        return sys.executable
    else:
        # Get the path to the script file
        return __file__

def fetch_image(driver:webdriver.Chrome, count) -> None:
    try:
        WebDriverWait(driver, 1).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'img[src*="https://images.classtime.com/gopollock/image/upload/"]'))
        )

        image = driver.find_element(By.CSS_SELECTOR, 'img[src*="https://images.classtime.com/gopollock/image/upload/"]')



        # build images directory relative to the script/executable
        images_dir = Path(get_executable_path()).parent / "images"
        images_dir = images_dir.resolve()
        images_dir.mkdir(exist_ok=True, parents=True)

        path = images_dir / f"{count}.png"

        saved = image.screenshot(str(path))
        if not saved:
            logging.error(f"Failed to save image of question #{count}")
            return None

        return str(path)
    except (TimeoutException, NoSuchElementException) as e:
        logging.debug(f"No image found for question #{count}: {e}")
        return None
    except WebDriverException as e:
        logging.warning(f"WebDriver error while saving image for question #{count}: {e}")
        return None


def get_images_dir() -> Path:
    """Return the images directory Path (resolved)."""
    images_dir = Path(get_executable_path()).parent / "images"
    return images_dir.resolve()


def clear_images_dir() -> None:
    """Delete all files in the images directory. Creates directory if missing."""
    images_dir = get_images_dir()
    if images_dir.exists() and images_dir.is_dir():
        for item in images_dir.iterdir():
            try:
                if item.is_file() or item.is_symlink():
                    item.unlink()
                elif item.is_dir():
                    shutil.rmtree(item)
            except Exception:
                # ignore failures to remove specific items
                pass
    else:
        images_dir.mkdir(parents=True, exist_ok=True)



def resize_cell_text(text):
    l = len(text)
    if l>15:
        i = (l//15)*15
        while i>0:
            i-=15
            text = f'{text[:i]}\n{text[i:]}'

    return text



def get_table_contents(driver:webdriver.Chrome, count) -> tuple[str, bool]:
    result = ''

    try:
        WebDriverWait(driver, 1).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'div[data-testid="student-categorizer-answers-form"]'))
        )

        table_div = driver.find_element(By.CSS_SELECTOR, 'div[data-testid="student-categorizer-answers-form"]')
        table_tag = table_div.find_element(By.CSS_SELECTOR, 'table[role="grid"]')
        

        soup = bs(table_tag.get_attribute("outerHTML"), "html.parser")
        table = soup.find("table")

        # Extract data
        rows = table.find_all("tr")
        data = [[resize_cell_text(cell.text) for cell in row.find_all(["td", "th"])] for row in rows]
        

        return (tabulate(data, tablefmt="grid"), True)

        


    except (TimeoutException, NoSuchElementException) as e:
        logging.debug(f"No table contents found for question #{count}: {e}")
        return (result, False)
    except WebDriverException as e:
        logging.warning(f"WebDriver error when reading table for question #{count}: {e}")
        return (result, False)
    



def get_additional_info(driver:webdriver.Chrome) -> tuple[str, bool]:

    result = ''

    try:
        WebDriverWait(driver, 1).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, f'span[data-text="true"]'))
        )

        data_fields = driver.find_elements(By.CSS_SELECTOR, f'span[data-text="true"]')


        #additional_info = additional_info_div.find_element(By.CSS_SELECTOR, 'span[data-text="true"]')
                                        # additionla info is always first
        for i in range(len(data_fields)):
            result += f'  Additional info {i+1}: {data_fields[i].get_attribute("innerHTML")}\n'
        

    except (TimeoutException, NoSuchElementException) as e:
        logging.debug(f"No additional info found: {e}")
        return ('', False)
    except WebDriverException as e:
        logging.warning(f"WebDriver error when fetching additional info: {e}")
        return ('', False)

    return (result, True)
    
