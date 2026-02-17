import json
import logging
import os
import time
from typing import Dict, List, Optional
from urllib.parse import urlencode

import requests

from config import (
    SCRAPINGANT_API_URL,
    REDFIN_API_BASE_URL,
    REDFIN_BASE_URL,
    PROXY_COUNTRY,
    BROWSER,
    DEFAULT_TIMEOUT,
    MAX_RETRIES,
    RETRY_DELAY,
    DEFAULT_NUM_HOMES,
    DEFAULT_SORT,
)
from models import RentalListing
from utils import format_address, get_property_type, get_coordinates, truncate_description

logger = logging.getLogger(__name__)


class RedfinScraper:
    def __init__(
        self,
        api_key: str,
        timeout: int = DEFAULT_TIMEOUT,
    ):
        self.api_key = api_key or os.environ.get("SCRAPINGANT_API_KEY", "")
        if not self.api_key:
            raise ValueError(
                "ScrapingAnt API key required. Set SCRAPINGANT_API_KEY env var or use --api-key."
            )
        self.timeout = timeout
        self.session = requests.Session()

    def _build_search_url(
        self,
        polygon: str,
        market: str = "boise",
        num_homes: int = DEFAULT_NUM_HOMES,
        sort: str = DEFAULT_SORT,
        uipt: str = "1,2,3",
        sf: str = "1,2,3,5,6,7",
        **extra_params,
    ) -> str:
        """Build the Redfin rentals search API URL.

        Args:
            polygon: Coordinate string "lon1 lat1,lon2 lat2,...,lon1 lat1"
            market: Redfin market identifier (e.g. "boise", "seattle")
            num_homes: Maximum number of homes to return
            sort: Sort order (e.g. "square-footage-asc", "redfin-recommended-asc")
            uipt: Property types filter (1=House, 2=Condo, 3=Townhouse)
            sf: Search filters
            **extra_params: Additional query parameters
        """
        params = {
            "al": "1",
            "isRentals": "true",
            "market": market,
            "num_homes": str(num_homes),
            "ord": sort,
            "page_number": "1",
            "poly": polygon,
            "sf": sf,
            "start": "0",
            "status": "9",
            "uipt": uipt,
            "use_max_pins": "true",
            "v": "8",
            "zoomLevel": "11",
        }
        params.update(extra_params)
        return f"{REDFIN_API_BASE_URL}?{urlencode(params)}"

    def _fetch_page(self, url: str) -> Optional[Dict]:
        """Fetch a page via ScrapingAnt and return parsed JSON."""
        sa_params = {
            "url": url,
            "x-api-key": self.api_key,
            "browser": BROWSER,
            "proxy_country": PROXY_COUNTRY,
        }

        for attempt in range(MAX_RETRIES):
            try:
                logger.debug(f"Fetching (attempt {attempt + 1}): {url}")
                response = self.session.get(
                    SCRAPINGANT_API_URL,
                    params=sa_params,
                    timeout=self.timeout,
                )

                if response.status_code == 429:
                    wait = RETRY_DELAY * (2 ** attempt)
                    logger.warning(f"Rate limited (429). Waiting {wait}s...")
                    time.sleep(wait)
                    continue

                response.raise_for_status()
                data = json.loads(response.text)
                return data

            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse JSON response: {e}")
                logger.debug(f"Response text: {response.text[:500]}")
                return None
            except requests.exceptions.RequestException as e:
                logger.warning(
                    f"Attempt {attempt + 1}/{MAX_RETRIES} failed: {e}"
                )
                if attempt < MAX_RETRIES - 1:
                    time.sleep(RETRY_DELAY * (attempt + 1))
                else:
                    logger.error(f"All {MAX_RETRIES} attempts failed for {url}")
                    return None

        return None

    def _parse_listings(self, data: Dict) -> List[RentalListing]:
        """Extract RentalListing objects from Redfin API JSON response."""
        homes = data.get("homes", [])
        listings = []

        for item in homes:
            try:
                home_data = item.get("homeData", {})
                rental_ext = item.get("rentalExtension", {})
                address_info = home_data.get("addressInfo", {})

                lat, lon = get_coordinates(address_info)
                rent_range = rental_ext.get("rentPriceRange", {})
                bed_range = rental_ext.get("bedRange", {})
                bath_range = rental_ext.get("bathRange", {})
                sqft_range = rental_ext.get("sqftRange", {})

                relative_url = home_data.get("url", "")
                full_url = f"{REDFIN_BASE_URL}{relative_url}" if relative_url else ""

                listing = RentalListing(
                    property_id=str(home_data.get("propertyId", "")),
                    rental_id=rental_ext.get("rentalId", ""),
                    property_type=get_property_type(home_data.get("propertyType")),
                    address=format_address(address_info),
                    city=address_info.get("city", ""),
                    state=address_info.get("state", ""),
                    zip_code=address_info.get("zip", ""),
                    price_min=rent_range.get("min"),
                    price_max=rent_range.get("max"),
                    bedrooms_min=bed_range.get("min"),
                    bedrooms_max=bed_range.get("max"),
                    bathrooms_min=bath_range.get("min"),
                    bathrooms_max=bath_range.get("max"),
                    sqft_min=sqft_range.get("min"),
                    sqft_max=sqft_range.get("max"),
                    lat=lat,
                    lon=lon,
                    url=full_url,
                    description=truncate_description(rental_ext.get("description", "")),
                    feed_source=rental_ext.get("feedSource", ""),
                    last_updated=rental_ext.get("lastUpdated", ""),
                    date_available=rental_ext.get("dateAvailable", ""),
                    num_available_units=rental_ext.get("numAvailableUnits"),
                )
                listings.append(listing)
            except Exception as e:
                logger.warning(f"Failed to parse listing: {e}")
                continue

        return listings

    def scrape(
        self,
        polygon: str,
        market: str = "boise",
        num_homes: int = DEFAULT_NUM_HOMES,
        sort: str = DEFAULT_SORT,
        uipt: str = "1,2,3",
        sf: str = "1,2,3,5,6,7",
        **extra_params,
    ) -> List[RentalListing]:
        """Scrape Redfin rental listings.

        The Redfin rentals API returns all matching results in a single response,
        so no pagination loop is needed.
        """
        url = self._build_search_url(
            polygon=polygon,
            market=market,
            num_homes=num_homes,
            sort=sort,
            uipt=uipt,
            sf=sf,
            **extra_params,
        )
        logger.info(f"Fetching rental listings for market '{market}'")

        data = self._fetch_page(url)
        if not data:
            logger.error("Failed to fetch data.")
            return []

        num_matched = data.get("numMatchedHomes", 0)
        logger.info(f"API reports {num_matched} matched homes")

        listings = self._parse_listings(data)
        logger.info(f"Scraping complete. Parsed {len(listings)} listings")
        return listings
