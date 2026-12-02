# Architecture

Each module in src/ owns one concept. Loans depend on nothing; fees and
notifications read loans; search reads books through the text utilities.
There is no database: everything is in memory, which keeps the example small.
