# app/scraping/utils.py

import re


class ScrapeUtils:
    @staticmethod
    def scroll_page(sb, scroll_step=750, max_scroll_retries=2, sleep_time=0.7):
        scroll_position = 0
        retries = 0
        while retries < max_scroll_retries:
            try:
                print("Scrolling to load more items...")
                sb.cdp.evaluate(f"window.scrollTo({scroll_position}, {scroll_position + scroll_step});")
                scroll_position += scroll_step
                sb.sleep(sleep_time)

                new_height = sb.cdp.evaluate("return document.body.scrollHeight")
                if scroll_position >= new_height:
                    retries += 1
                    print(f"No new items loaded. Retry {retries}/{max_scroll_retries}...")
                else:
                    retries = 0
            except Exception as e:
                raise RuntimeError(f"[ERROR] Error during scrolling: {e}")

    @staticmethod
    def parse_int_from_text(text, default=0):
        try:
            return int(text)
        except Exception:
            return default

    @staticmethod
    def parse_price_range(text, currency_symbol="Rp", default="0"):
        try:
            if text is None:
                return default, default

            normalized = str(text).replace(currency_symbol, "").strip()
            normalized = normalized.replace(" ", "")

            parts = re.split(r"\s*-\s*", normalized)
            if len(parts) == 2:
                return parts[0].strip() or default, parts[1].strip() or default

            if normalized:
                return normalized, normalized

            return default, default
        except Exception:
            return default, default

    @staticmethod
    def parse_discount_percent(text, default=0):
        try:
            if text is None:
                return default

            digits = re.sub(r"[^\d]", "", str(text))
            if not digits:
                return default

            return int(digits)
        except Exception:
            return default

