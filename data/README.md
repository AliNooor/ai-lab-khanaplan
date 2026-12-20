# Data and sources

| File | What | Source |
|---|---|---|
| `raw/prices.csv` | 36 prices | see below |
| `raw/usda_nutrition.csv` | calories and protein per 100 g, share that is eaten | USDA FoodData Central, SR Legacy (2018), made by `scripts/extract_usda.py`. The eaten share (bones, peels) is an estimate |
| `dishes.csv` | 30 dishes with their Pakistani names | own list |
| `dish_ingredients.csv` | grams for 1 adult serving, as bought | typical home portions, **not weighed or taken from one recipe site** |

## Prices

Price per kg = `market_price / pack_kg * adjust`

- **PBS** (20 prices): average retail prices, [PBS weekly SPI report, 17 December 2026](https://www.pbs.gov.pk/wp-content/uploads/2020/07/Executive-Summary-SPI-Report_17.12.2026.pdf).
  PBS gives the price of live chicken, so it is divided by 0.65 (meat from a live bird), and by 0.68 more for keema.
- **AMIS** (11 prices): [Rawalpindi mandi rates](https://www.saabkuch.pk/mandi-rates/c-rawalpindi), published by
  AMIS, Government of Punjab, 16 to 20 December 2026. These are wholesale, so a shop markup is added. The markup is measured
  on items that are in both lists:

  | Item | PBS shop price | Mandi price | Ratio |
  |---|---|---|---|
  | Pyaz | 104 | 70 | 1.49 |
  | Aloo | 61 | 34 | 1.80 |
  | Tamatar | 85 | 70 | 1.21 |
  | Lehsan | 442 | 397 | 1.11 |
  | **Vegetables, middle value** | | | **1.35** |
  | Daal mash | 477 | 445 | 1.07 |
  | Cheeni | 133 | 122 | 1.09 |
  | Daal masoor | 266 | 215 | 1.24 |
  | Daal chana | 302 | 240 | 1.26 |
  | Daal moong | 349 | 275 | 1.27 |
  | Chawal (IRRI) | 155 | 108 | 1.43 |
  | **Dry goods, middle value** | | | **1.25** |

- **ESTIMATE** (5 prices): maida, suji, laal lobia, safaid lobia and machli. No official price was found, so these
  come from older wholesale figures and one online fish seller. **Check them in your own market first.**

## Change a price

Edit `raw/prices.csv` and run the tests. For the website, also run `python scripts/make_seed.py` and paste
`supabase/seed.sql` into the Supabase SQL editor. The site picks it up within 10 minutes.

## Names

Dishes use the names people say in Pakistan: Laal lobia (not rajma), Besan ka puda (not besan cheela),
Karhi pakora (not kadhi), Aloo gobhi, Baingan ka bharta, Machli ka salan, Anday ka salan, Lahori chanay.
