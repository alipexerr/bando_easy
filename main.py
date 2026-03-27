from src.scrapers.Acquistinretepa import AcquistinretepaScraper
from src.database.db_manager import DBManager

def main():
    db_manager = DBManager()
    scraper = AcquistinretepaScraper(db_manager)
    url = "https://www.acquistinretepa.it/opencms/opencms/vetrina_bandi.html#!#post_call_position"
    scraper.scrape(url)
    

if __name__ == "__main__":
    main()