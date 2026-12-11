"""Explicit planning scenarios. Outputs are conditional on user assumptions."""


def market_projection(buyers, purchase_rate, units_per_buyer, price, reachable, capture, growth):
    rows = []
    for offset, year in enumerate(range(2027, 2032)):
        tam = buyers * purchase_rate * units_per_buyer * (1 + growth) ** offset
        sam = tam * reachable
        som = sam * capture
        rows.append({
            "Year": year, "TAM units": tam, "SAM units": sam, "SOM units": som,
            "TAM INR ex GST": tam * price, "SAM INR ex GST": sam * price,
            "SOM INR ex GST": som * price,
        })
    return rows
