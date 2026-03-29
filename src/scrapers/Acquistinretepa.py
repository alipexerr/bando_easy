from src.scrapers.BaseScraper import BaseScraper
from datetime import datetime

class AcquistinretepaScraper(BaseScraper):
    def scrape(self, url):
        page = self.start_browser()
        page.goto(url)
        page.wait_for_selector("#cookie_accept", state="visible")
        page.locator("#cookie_accept").click() # to handle the cookie consent pop-up
        now = datetime.now() # get the current date and time
        full_text = page.locator(".results-range").inner_text() # get text for number of cards from the page
        full_number_of_cards = int(full_text.split('di')[-1].split()[0]) # extract the number from the text

        all_titles = []  # to store all titles
        seen_links = set()  # to track seen links and avoid duplicates
        processed_links = set()  # to track processed links and avoid reprocessing
        while len(processed_links) < full_number_of_cards:
            
            page.wait_for_selector(".listVetrina", state="visible")  # wait for the card titles to be visible
            card_elements = page.locator(".listVetrina").all()  # get all card elements on the current page
            
            for card in card_elements:
                
                anchor = card.locator("a.text-bandi-title")
                title = anchor.inner_text().strip()
                relative_link = anchor.get_attribute("href")
                expiary_date = card.locator("span.font-bold").nth(1).inner_text().strip() # get the expiry date text
                clean_date = expiary_date.replace(" ", "") 
                expiry_dt = datetime.strptime(clean_date, "%d/%m/%Y")

                full_link = f"https://www.acquistinretepa.it{relative_link}" if relative_link else None  # construct the full link

                if full_link:
                    processed_links.add(full_link)  # add the link to the set of processed links
                    if full_link not in seen_links and expiry_dt > now:  # check if the link is valid, not seen before, and not expired
                        all_titles.append({
                            "title": title,  # get the title text
                            "link": full_link,  # add the full link to the title dictionary
                            "expiary_date": expiary_date  # add the expiry date to the title
                        })  # add the full link to the list of titles
                        seen_links.add(full_link)  # add the link to the set of seen links

            if len(processed_links) < full_number_of_cards:
                next_button = page.locator(".bi.bi-chevron-right")
                if next_button.is_visible():
                    next_button.click()  # click the next page button
                    page.wait_for_load_state("networkidle")  # waits for all XHR/fetch to settle
                    page.wait_for_selector(".listVetrina", state="visible")   # then wait for new content
                else:
                    break  # exit the loop if there are no more pages   
    
        self.db.insert_tender(all_titles)  # insert the unique titles into the database
        db_tenders = self.db.get_all_tenders()  # retrieve all tenders from the database
        for tender in db_tenders:
            print(tender)  # print each tender record

        self.close_browser()