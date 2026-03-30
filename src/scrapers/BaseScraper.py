from playwright.sync_api import sync_playwright

class BaseScraper:
    def __init__(self, db_manager):
        self.db = db_manager
        self.browser = None
        self.context = None
        self.pw = None

    def start_browser(self, headless=True):
        self.pw = sync_playwright().start()
        self.browser = self.pw.chromium.launch(headless=headless)
        self.context = self.browser.new_context()
        return self.context.new_page()
    
    def close_browser(self):
        if self.browser:
            self.browser.close()
        if self.pw:
            self.pw.stop()

    def scrape(self):
        raise NotImplementedError("Subclasses must implement the scrape method.")
