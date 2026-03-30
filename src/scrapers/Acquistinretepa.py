import re
from datetime import datetime

from src.scrapers.BaseScraper import BaseScraper


class AcquistinretepaScraper(BaseScraper):
    BASE_URL = "https://www.acquistinretepa.it"
    PLATFORM_NAME = "Acquisti in Rete PA"
    CONTRACTING_AUTHORITY = "Consip S.p.A."
    TYPE_LABELS = {
        "AQ": "Accordo quadro",
        "CONVENZIONI": "Convenzione",
        "SDA": "Sistema dinamico di acquisizione",
        "MEPA": "Mercato elettronico",
        "M": "Mercato elettronico",
    }

    def scrape(self, url):
        page = self.start_browser(headless=True)
        all_titles = []

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=120000)
            self._dismiss_cookie_banner(page)

            full_number_of_cards = self._get_total_results(page)
            print(f"Total tenders found: {full_number_of_cards}")

            seen_links = set()
            processed_links = set()

            while len(processed_links) < full_number_of_cards:
                page.wait_for_selector(".listVetrina", state="visible", timeout=30000)
                card_elements = page.locator(".listVetrina")
                current_page_count = card_elements.count()
                new_links_on_page = 0

                for index in range(current_page_count):
                    card = card_elements.nth(index)
                    tender = self._parse_card(card)
                    if not tender:
                        continue

                    processed_links.add(tender["link"])
                    if tender["link"] in seen_links or not self._is_future_date(tender["expiry_date"]):
                        continue

                    print(f"Scraping inner details for: {tender['title'][:80]}")
                    detail_page = self.context.new_page()
                    try:
                        tender.update(self.read_links(detail_page, tender["link"], tender["title"]))
                    finally:
                        detail_page.close()

                    if not tender.pop("_is_relevant", True):
                        continue

                    all_titles.append(tender)
                    seen_links.add(tender["link"])
                    new_links_on_page += 1

                if len(processed_links) >= full_number_of_cards:
                    break

                if not self._go_to_next_page(page):
                    break

                if new_links_on_page == 0:
                    break

            self.db.insert_tender(all_titles)
            self.db.delete_missing_tenders(
                self.PLATFORM_NAME,
                [title["link"] for title in all_titles],
            )
        finally:
            self.close_browser()

    def _dismiss_cookie_banner(self, page):
        for selector in ("#cookie_accept", "text=CHIUDI"):
            try:
                banner = page.locator(selector).first
                if banner.count() > 0 and banner.is_visible():
                    banner.click()
                    page.wait_for_timeout(500)
                    return
            except Exception:
                continue

    def _get_total_results(self, page):
        page.wait_for_selector(".results-range", timeout=30000)
        full_text = page.locator(".results-range").first.inner_text()
        match = re.search(r"di\s+(\d+)\s+risultati", full_text)
        if not match:
            raise ValueError(f"Unable to parse total tender count from: {full_text}")
        return int(match.group(1))

    def _parse_card(self, card):
        anchor = card.locator("a.text-bandi-title").first
        if anchor.count() == 0:
            return None

        title = " ".join(anchor.inner_text().split())
        relative_link = anchor.get_attribute("href")
        if not relative_link:
            return None

        date_matches = re.findall(r"\d{2}\s*/\s*\d{2}\s*/\s*\d{4}", card.inner_text())
        expiry_date = re.sub(r"\s+", "", date_matches[-1]) if date_matches else "N/A"

        return {
            "title": title,
            "link": f"{self.BASE_URL}{relative_link}",
            "expiry_date": expiry_date,
        }

    def _is_future_date(self, expiry_date):
        if not expiry_date or expiry_date == "N/A":
            return False

        try:
            expiry_dt = datetime.strptime(expiry_date, "%d/%m/%Y")
        except ValueError:
            return False

        return expiry_dt.date() >= datetime.now().date()

    def _go_to_next_page(self, page):
        next_button = page.locator("li.page-item button[aria-label='Next'], .bi.bi-chevron-right").first
        if next_button.count() == 0 or not next_button.is_visible() or not next_button.is_enabled():
            return False

        current_first_link = page.locator("a.text-bandi-title").first.get_attribute("href")
        next_button.click()

        try:
            page.wait_for_function(
                """
                previousHref => {
                    const link = document.querySelector('a.text-bandi-title');
                    return link && link.getAttribute('href') !== previousHref;
                }
                """,
                arg=current_first_link,
                timeout=30000,
            )
        except Exception:
            page.wait_for_load_state("networkidle", timeout=30000)

        return True

    def read_links(self, page, url, title):
        page.goto(url, wait_until="domcontentloaded", timeout=120000)
        page.wait_for_timeout(1500)

        body_text = self._normalized_text(page.locator("body").inner_text())
        details = {
            "platform_name": self.PLATFORM_NAME,
            "procedure_type": "N/A",
            "contract_type": "N/A",
            "appalto_category": "N/A",
            "merceological_area": "N/A",
            "execution_location": "N/A",
            "contracting_authority": self.CONTRACTING_AUTHORITY,
            "cpv": "N/A",
            "publication_date": "N/A",
            "last_update_date": "N/A",
            "sector_type": "N/A",
            "evaluation_date": "N/A",
            "award_criteria": "N/A",
            "all_cigs": "N/A",
            "contract_duration": "N/A",
            "number_of_lots": None,
            "contact_email": "N/A",
            "rup": "N/A",
            "amount_details": "N/A",
            "total_amount": 0.0,
            "n_bando": "N/A",
            "codice_sigef": "N/A",
            "lotti_details": "N/A",
            "_is_relevant": True,
        }

        def get_text(label):
            return self._get_list_item_value(page, label)

        details["contract_type"] = get_text("Tipologia contratto")
        details["appalto_category"] = get_text("Tipologia appalto")
        details["n_bando"] = get_text("N. bando")
        details["codice_sigef"] = get_text("Codice Sigef")
        details["procedure_type"] = self._extract_procedure_type(body_text)
        details["merceological_area"] = self._extract_merceological_area(body_text, title)
        details["publication_date"] = self._extract_date_after_label(body_text, "Data inizio: Dal")
        details["last_update_date"] = self._extract_date_after_label(
            body_text, "Data di pubblicazione del bando"
        )
        if details["last_update_date"] == "N/A":
            details["last_update_date"] = details["publication_date"]
        details["evaluation_date"] = self._extract_date_after_label(
            body_text, "Data e ora termine ultimo ricezione offerte"
        )
        details["contract_duration"] = self._extract_contract_duration(body_text)
        details["number_of_lots"] = self._extract_number_of_lots(page, body_text)
        details["contact_email"] = self._extract_email(body_text)
        details["rup"] = self._extract_rup(body_text)
        details["cpv"] = self._extract_cpv(body_text)
        details["execution_location"] = self._extract_execution_location(body_text)
        details["sector_type"] = self._extract_sector_type(body_text)

        lotto_details = self.get_lotti_info(page)
        details["lotti_details"] = self._format_lotti_descriptions(lotto_details)
        details["amount_details"] = self._format_amount_details(lotto_details)
        details["all_cigs"] = self._format_cig_details(lotto_details)
        details["award_criteria"] = self._format_award_criteria(lotto_details)
        details["total_amount"] = round(
            sum(lotto["amount_value"] for lotto in lotto_details if lotto.get("amount_value") is not None),
            2,
        )

        if details["number_of_lots"] is None and lotto_details:
            details["number_of_lots"] = len(lotto_details)

        if details["appalto_category"] == "N/A" and details["merceological_area"] != "N/A":
            details["appalto_category"] = details["merceological_area"]

        details["_is_relevant"] = self._is_relevant_tender(title, body_text, details)

        return details

    def get_lotti_info(self, page):
        lotti_results = []

        try:
            page.wait_for_selector("div.boxLotti", timeout=10000)
        except Exception:
            return lotti_results

        lotto_cards = page.locator("div.boxLotti")
        for index in range(lotto_cards.count()):
            lotto = lotto_cards.nth(index)
            amount_text = self._extract_lotto_field(lotto, "Base d'asta")
            lotto_data = {
                "description": self._extract_lotto_title(lotto),
                "cig": self._extract_lotto_field(lotto, "CIG"),
                "amount": amount_text,
                "amount_value": self._parse_amount(amount_text),
                "criterion": self._extract_lotto_field(lotto, "Criterio di aggiudicazione"),
            }
            lotti_results.append(
                {
                    "description": lotto_data["description"],
                    "cig": lotto_data["cig"],
                    "amount": lotto_data["amount"],
                    "amount_value": lotto_data["amount_value"],
                    "criterion": lotto_data["criterion"],
                }
            )

        return lotti_results

    def _get_list_item_value(self, page, label):
        selector = f"li.initiave-item:has-text('{label}')"
        item = page.locator(selector).first
        if item.count() == 0:
            return "N/A"

        text = self._normalized_text(item.inner_text())
        if text.startswith(label):
            value = text[len(label):].strip()
            return value or "N/A"

        return text or "N/A"

    def _extract_procedure_type(self, body_text):
        match = re.search(r"Tipologia:\s*([A-Z]+)", body_text)
        if not match:
            return "N/A"
        code = match.group(1)
        return self.TYPE_LABELS.get(code, code)

    def _extract_merceological_area(self, body_text, title):
        match = re.search(rf"Tipologia:\s*[A-Z]+\s+(.*?)\s+{re.escape(title)}", body_text)
        return match.group(1).strip() if match else "N/A"

    def _extract_date_after_label(self, body_text, label):
        pattern = rf"{re.escape(label)}\s+(\d{{2}}/\d{{2}}/\d{{4}}(?:\s+\d{{2}}:\d{{2}})?)"
        match = re.search(pattern, body_text)
        return match.group(1) if match else "N/A"

    def _extract_contract_duration(self, body_text):
        parts = []
        patterns = (
            r"Durata dell[’']Accordo quadro:\s*([^\.]+?(?:mesi|giorni))",
            r"Durata della Convenzione:\s*([^\.]+?(?:mesi|giorni))",
            r"Durata dei contratti:\s*([^\.]+?(?:mesi|giorni))",
            r"Durata dei contratti esecutivi:\s*([^\.]+?(?:mesi|giorni))",
        )
        for pattern in patterns:
            match = re.search(pattern, body_text, flags=re.IGNORECASE)
            if match:
                value = match.group(1).strip()
                if value not in parts:
                    parts.append(value)
        return " | ".join(parts) if parts else "N/A"

    def _extract_number_of_lots(self, page, body_text):
        value = self._get_list_item_value(page, "Lotti")
        if value != "N/A" and value.isdigit():
            return int(value)

        match = re.search(r"\bLotti\s+(\d+)\b", body_text)
        if match:
            return int(match.group(1))
        return None

    def _extract_email(self, body_text):
        match = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", body_text)
        return match.group(0) if match else "N/A"

    def _extract_rup(self, body_text):
        match = re.search(r"RUP\s*[:\-]?\s*([A-ZÀ-ÖØ-Þ][^:]{3,80})", body_text)
        return match.group(1).strip() if match else "N/A"

    def _extract_cpv(self, body_text):
        match = re.search(r"CPV\s+(.*?)\s+(?:Categorie|Informazioni aggiuntive|Documenti|Notizie correlate)", body_text)
        return match.group(1).strip() if match else "N/A"

    def _extract_execution_location(self, body_text):
        patterns = (
            r"Luogo di esecuzione\s*[:\-]?\s*(.*?)\s+(?:Stazione appaltante|Ente committente|Documenti|Data)",
            r"Comune di esecuzione\s*[:\-]?\s*(.*?)\s+(?:Stazione appaltante|Ente committente|Documenti|Data)",
        )
        for pattern in patterns:
            match = re.search(pattern, body_text, flags=re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return "N/A"

    def _extract_sector_type(self, body_text):
        if "settore ordinario" in body_text.lower():
            return "Ordinario"
        if "settore speciale" in body_text.lower() or "settore straordinario" in body_text.lower():
            return "Straordinario"
        return "N/A"

    def _extract_lotto_title(self, lotto):
        selectors = (
            ".title-modal-lotti h4.ng-binding",
            ".title-modal-lotti h4",
            "h4.ng-binding",
            "h4",
        )
        for selector in selectors:
            element = lotto.locator(selector).first
            if element.count() > 0:
                return self._normalized_text(element.inner_text())
        return "N/A"

    def _extract_lotto_field(self, lotto, label):
        selectors = (
            f'[aria-label="{label}"] .info-table-lotti',
            f'[aria-label="{label}"] p.info-table-lotti',
            f':text("{label}") + .info-table-lotti',
        )
        for selector in selectors:
            element = lotto.locator(selector).first
            if element.count() > 0:
                return self._normalized_text(element.inner_text().replace("\xa0", " "))

        raw_text = self._normalized_text(lotto.inner_text().replace("\xa0", " "))
        match = re.search(
            rf"{re.escape(label)}\s+(.*?)\s+(?:CIG|Base d'asta|Criterio di aggiudicazione|$)",
            raw_text,
        )
        return match.group(1).strip() if match else "N/A"

    def _parse_amount(self, amount_text):
        if not amount_text or amount_text == "N/A":
            return None

        cleaned = (
            amount_text.replace("€", "")
            .replace(".", "")
            .replace(",", ".")
            .replace(" ", "")
            .strip()
        )
        try:
            return float(cleaned)
        except ValueError:
            return None

    def _format_lotti_descriptions(self, lotto_details):
        descriptions = [
            lotto["description"]
            for lotto in lotto_details
            if lotto.get("description") and lotto["description"] != "N/A"
        ]
        return " | ".join(descriptions) if descriptions else "N/A"

    def _format_amount_details(self, lotto_details):
        amounts = [
            lotto["amount"]
            for lotto in lotto_details
            if lotto.get("amount") and lotto["amount"] != "N/A"
        ]
        return " | ".join(amounts) if amounts else "N/A"

    def _format_cig_details(self, lotto_details):
        cigs = [
            lotto["cig"]
            for lotto in lotto_details
            if lotto.get("cig") and lotto["cig"] != "N/A"
        ]
        return ", ".join(cigs) if cigs else "N/A"

    def _format_award_criteria(self, lotto_details):
        criteria = []
        for lotto in lotto_details:
            criterion = lotto.get("criterion")
            if criterion and criterion != "N/A" and criterion not in criteria:
                criteria.append(criterion)
        return " | ".join(criteria) if criteria else "N/A"

    def _normalized_text(self, value):
        return " ".join(value.split())

    def _is_relevant_tender(self, title, body_text, details):
        lowered = body_text.lower()
        qualification_markers = (
            "documentazione per l’abilitazione",
            "documentazione per l'abilitazione",
            "abilitarsi",
            "apertura del bando",
        )
        if any(marker in lowered for marker in qualification_markers):
            has_tender_signals = any(
                details.get(field) not in ("N/A", None, "")
                for field in ("all_cigs", "amount_details", "award_criteria")
            )
            if not has_tender_signals:
                return False

        if title.strip().lower() in {"beni", "servizi", "lavori", "veicoli"}:
            if details.get("all_cigs") == "N/A" and details.get("amount_details") == "N/A":
                return False

        return True
