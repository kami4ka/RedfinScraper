import os

# ScrapingAnt API
SCRAPINGANT_API_URL = "https://api.scrapingant.com/v2/general"
SCRAPINGANT_API_KEY = os.environ.get("SCRAPINGANT_API_KEY", "")

# Redfin Rentals API
REDFIN_API_BASE_URL = "https://www.redfin.com/stingray/api/v1/search/rentals"
REDFIN_BASE_URL = "https://www.redfin.com"

# ScrapingAnt request settings
PROXY_COUNTRY = "US"
BROWSER = "false"

# Request settings
DEFAULT_TIMEOUT = 120
MAX_RETRIES = 3
RETRY_DELAY = 2

# Redfin API defaults
DEFAULT_NUM_HOMES = 350
DEFAULT_SORT = "square-footage-asc"

# Redfin property type codes
# uipt parameter: 1=House, 2=Condo, 3=Townhouse, 4=Multi-Family, 5=Land, 6=Other
PROPERTY_TYPE_MAP = {
    1: "House",
    2: "Condo",
    3: "Townhouse",
    4: "Multi-Family",
    5: "Land",
    6: "Other",
    13: "Apartment",
}

# Output
DEFAULT_OUTPUT_PATH = "output/redfin_rentals.csv"

CSV_FIELDS = [
    "property_id",
    "rental_id",
    "property_type",
    "address",
    "city",
    "state",
    "zip_code",
    "price_min",
    "price_max",
    "bedrooms_min",
    "bedrooms_max",
    "bathrooms_min",
    "bathrooms_max",
    "sqft_min",
    "sqft_max",
    "lat",
    "lon",
    "url",
    "description",
    "feed_source",
    "last_updated",
    "date_available",
    "num_available_units",
    "date_scraped",
]
