"""Loaders: turn raw public files into database rows."""

# 3rd character of the 12-character Census government ID.
GOV_TYPE = {
    "0": "state",
    "1": "county",
    "2": "municipal",
    "3": "township",
    "4": "special_district",
    "5": "school_district",
}
