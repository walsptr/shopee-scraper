# app/scraping/handlers/product_scraper.py

import re
from ..models import ProductData
from ..utils import ScrapeUtils

class ProductScraper:
    """
    Handles for collecting main product details, such as name, price, description, rating, and seller.
    """
    def __init__(self, variant_scraper):
        self.variant_scraper = variant_scraper

    def scrape_product_details(self, sb, url):
        sb.cdp.get(url)
        sb.sleep(3)

        # Extract seller_id, product_id
        match = re.search(r"i\.(\d+)\.(\d+)", url)
        if match:
            seller_id = match.group(1)
            product_id = match.group(2)
            print(f"Seller ID: {seller_id}")
            print(f"Product ID: {product_id}")
        else:
            seller_id = None
            product_id = None
            print("Seller ID and Product ID not found in URL.")

        # Name
        try:
            xpath = "//span[@class='oh0Xh2']"
            sb.cdp.wait_for_element_visible(xpath, timeout=20)
            product_name = sb.cdp.get_text(xpath)
        except Exception as e:
            print(f"Error getting product name: {e}")
            product_name = ""

        # Description
        try:
            description_elements = sb.cdp.find_elements("//div[@class='e8lZp3']//p[@class='QN2lPu']", timeout=10)
            product_description = "\n".join([elem.text for elem in description_elements])
        except Exception as e:
            print(f"Error during description: {e}")
            product_description = ""

        # Price
        min_price = max_price = "0"
        original_price_min = original_price_max = "0"
        final_price_min = final_price_max = "0"
        discount_percent = 0
        try:
            final_price_xpath = "//div[@class='IZPeQz B67UQ0']"
            original_price_xpath = "//div[@class='ZA5sW5']"
            discount_percent_xpath = "//div[@class='vms4_3']"

            sb.cdp.wait_for_element_visible(final_price_xpath, timeout=10)
            final_price_text = sb.cdp.get_text(final_price_xpath)
            final_price_min, final_price_max = ScrapeUtils.parse_price_range(final_price_text)

            min_price = final_price_min
            max_price = final_price_max

            try:
                original_price_text = sb.cdp.get_text(original_price_xpath)
                original_price_min, original_price_max = ScrapeUtils.parse_price_range(original_price_text)
            except Exception:
                original_price_min = final_price_min
                original_price_max = final_price_max

            try:
                discount_percent_text = sb.cdp.get_text(discount_percent_xpath)
                discount_percent = ScrapeUtils.parse_discount_percent(discount_percent_text, default=0)
            except Exception:
                discount_percent = 0
        except Exception as e:
            print(f"Error during price: {e}")

        # Stock
        product_quantity = 0
        try:
            xpath = "//div[contains(@class,'ybxj32')]/div"

            sb.cdp.wait_for_element_visible(xpath, timeout=10)
            available_quantity = sb.cdp.get_text(xpath)
            product_quantity = int(available_quantity)
        except Exception as e:
            print(f"Error during quantity: {e}")

        # Category
        category_path = []
        try:
            cat_elements = sb.cdp.find_elements("//div[contains(@class, 'idLK2l')]//a[@class='EtYbJs R7vGdX']", timeout=10)
            category_path = [el.text for el in cat_elements]
        except Exception as e:
            print(f"Error during category path: {e}")

        # Variants
        self.variant_scraper.results.clear()
        option_categories = self.variant_scraper.get_option_categories(sb)
        self.variant_scraper.select_and_scrape(sb, option_categories)
        
        all_variants = []
        for res in self.variant_scraper.results:
            variant_dict = {
                "options": {},
                "price": res["price"],
                "stock": res["stock"]
            }
            for cat in option_categories:
                variant_dict["options"][cat] = res["options"].get(cat, "")
            all_variants.append(variant_dict)

        # Rating
        average = None
        review_count = "0"
        sold_element = "0"
        star_counts = {"1": "0", "2": "0", "3": "0", "4": "0", "5": "0"}

        try:
            sb.cdp.wait_for_element_visible("button[class='flex e2p50f'] div[class='F9RHbS dQEiAI jMXp4d']", timeout=3)
            rating_element_2 = sb.cdp.get_text("button[class='flex e2p50f'] div[class='F9RHbS dQEiAI jMXp4d']")
            average = float(rating_element_2)

            sb.cdp.wait_for_element_visible("button[class='flex e2p50f'] div[class='F9RHbS']", timeout=3)
            rating_element_3 = sb.cdp.get_text("button[class='flex e2p50f'] div[class='F9RHbS']")
            review_count = rating_element_3
        except Exception as e:
            print(f"Error fetching rating/review: {e}")

        # Sold
        try:
            sb.cdp.wait_for_element_visible("div[class='flex mnzVGI'] span[class='AcmPRb']", timeout=10)
            sold_element = sb.cdp.get_text("div[class='flex mnzVGI'] span[class='AcmPRb']")
        except Exception as e:
            print(f"Error fetching sold element: {e}")

        # Star breakdown
        try:
            rating_button = "button.flex.e2p50f"

            sb.cdp.wait_for_element_visible(rating_button, timeout=20)
            sb.cdp.mouse_click(rating_button)
            sb.sleep(2)

            filter_selector = "div.product-rating-overview__filter"

            sb.cdp.wait_for_element_visible(filter_selector, timeout=20)

            filters = sb.cdp.find_elements(filter_selector)

            for f in filters:
                text = f.text.strip()
                # print(f"[DEBUG] {text}")

                # Contoh:
                # All
                # 5 star (17.5k)
                # 4 star (2.3k)

                match = re.search(r"([1-5])\s+star\s+\((.*?)\)", text, re.IGNORECASE)

                if match:
                    star = match.group(1)
                    count = match.group(2)
                    star_counts[star] = count

        except Exception as e:
            print(f"Error getting star ratings: {e}")

        rating_data = {
            "average": average,
            "reviewCount": review_count,
            "sold": sold_element,
            "starRating": star_counts
            }
        
        # Seller
        seller_name = "Unknown"
        seller_rating = "N/A"
        seller_response_rate = "N/A"
        seller_joined = "N/A"
        seller_products = "N/A"
        seller_response_time = "N/A"
        seller_follower = "N/A"

        try:
            sb.cdp.wait_for_element_visible("div[class='fV3TIn']", timeout=10)
            seller_name = sb.cdp.get_text("div[class='fV3TIn']")

            sb.cdp.wait_for_element_visible("a[class='YnZi6x aArpoe']", timeout=10)
            seller_products = sb.cdp.get_text("a[class='YnZi6x aArpoe'] span")

            seller_element = sb.cdp.find_elements("div[class='YnZi6x']", timeout=10)
            for sel in seller_element:
                label = sel.query_selector("label.ffHYws")
                span = sel.query_selector("span.Cs6w3G")
                if label and span:
                    if label.text == "Ratings":
                        seller_rating = span.text
                    elif label.text == "response rate":
                        seller_response_rate = span.text
                    elif label.text == "joined":
                        seller_joined = span.text
                    elif label.text == "response time":
                        seller_response_time = span.text
                    elif label.text == "follower":
                        seller_follower = span.text
        except Exception as e:
            print(f"Error fetching seller info: {e}")

        seller_data = {
            "id": seller_id,
            "name": seller_name,
            "rating": seller_rating,
            "responseRate": seller_response_rate,
            "joined": seller_joined,
            "product": seller_products,
            "responseTime": seller_response_time,
            "follower": seller_follower,
        }

        product_obj = ProductData(
            product_id=product_id,
            product_name=product_name,
            product_description=product_description,
            price_range=(min_price, max_price),
            price_details={
                "original_price_min": original_price_min,
                "original_price_max": original_price_max,
                "final_price_min": final_price_min,
                "final_price_max": final_price_max,
                "discount_percent": discount_percent,
            },
            total_quantity=product_quantity,
            category_path=category_path,
            url=url,
            variants=all_variants,
            rating=rating_data,
            seller=seller_data
        )

        return product_obj
