"""Public APIs to monitor. Add your own by appending to the list."""
SOURCES = [
    {"name": "open_meteo_coimbatore",
     "url": "https://api.open-meteo.com/v1/forecast?latitude=11.0168&longitude=76.9558"
            "&hourly=temperature_2m,relative_humidity_2m&forecast_days=3"},
    {"name": "github_duckdb_repo",
     "url": "https://api.github.com/repos/duckdb/duckdb"},
    {"name": "coingecko_prices",
     "url": "https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum&vs_currencies=usd,inr"},
    {"name": "frankfurter_usd_rates",
     "url": "https://api.frankfurter.dev/v1/latest?base=USD"},
]
