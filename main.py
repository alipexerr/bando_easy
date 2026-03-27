from playwright.sync_api import sync_playwright
from src.database.db_manager import DBManager
import datetime

db = DBManager()

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    context = browser.new_context()
    page = context.new_page()
    page.goto("https://www.acquistinretepa.it/opencms/opencms/vetrina_bandi.html#!#tipoVistaSection")
    page.wait_for_selector("#cookie_accept", state="visible")
    page.locator("#cookie_accept").click()
    # to handle the cookie consent pop-up

    full_text = page.locator(".results-range").inner_text() # get text for number of cards from the page
    full_number_of_cards = int(full_text.split('di')[-1].split()[0]) # extract the number from the text

    all_titles = set()  # to store unique card titles

    while len(all_titles) < full_number_of_cards:
        page.wait_for_selector(".text-bandi-title", state="visible")  # wait for the card titles to be visible
        title_elements = page.locator(".text-bandi-title").all_text_contents() # get all title elements on the current page
        
        for t in title_elements:
            all_titles.add(t.strip())  # add the title to the set, stripping any extra whitespace

        if len(all_titles) < full_number_of_cards:
            next_button = page.locator(".bi.bi-chevron-right")
            if next_button.is_visible():
                next_button.click()  # click the next page button
                page.wait_for_timeout(2000)  # wait for 2 seconds for the new page to load
            else:
                break  # exit the loop if there are no more pages   
    
    db.insert_tender(all_titles)  # insert the unique titles into the database
    db_tenders = db.get_all_tenders()  # retrieve all tenders from the database
    for tender in db_tenders:
        print(tender)  # print each tender record

    browser.close()