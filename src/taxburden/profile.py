"""Precompute one profile per government from its newest finance year.

profile: property tax, total spending that taxes are spread over, and the
share of those spending dollars that Census imputed rather than received.
profile_function: that spending by spending area.
Only lines with function_map.in_tax_allocation = 1 count as spending; fee
enterprises and transfers to other governments are left out.
"""

from __future__ import annotations

import sqlite3


def build(conn: sqlite3.Connection) -> int:
    conn.execute("DELETE FROM profile_function")
    conn.execute("DELETE FROM profile")
    conn.execute("""
        CREATE TEMP TABLE newest AS
        SELECT gov_id, max(fiscal_year) AS fiscal_year FROM finance_line GROUP BY gov_id
    """)
    conn.execute("""
        INSERT INTO profile (gov_id, fiscal_year, source, property_tax_thousands,
                             total_spending_thousands, imputed_share)
        SELECT f.gov_id, f.fiscal_year, min(f.source),
               sum(CASE WHEN f.item_code = 'T01' THEN f.amount_thousands ELSE 0 END),
               sum(CASE WHEN m.in_tax_allocation = 1 THEN f.amount_thousands ELSE 0 END),
               CASE WHEN sum(CASE WHEN m.in_tax_allocation = 1 THEN f.amount_thousands ELSE 0 END) > 0
                    THEN 1.0 * sum(CASE WHEN m.in_tax_allocation = 1 AND f.flag = 'I'
                                        THEN f.amount_thousands ELSE 0 END)
                         / sum(CASE WHEN m.in_tax_allocation = 1 THEN f.amount_thousands ELSE 0 END)
               END
        FROM finance_line f
        JOIN newest n ON n.gov_id = f.gov_id AND n.fiscal_year = f.fiscal_year
        LEFT JOIN function_map m ON m.item_code = f.item_code
        GROUP BY f.gov_id, f.fiscal_year
    """)
    conn.execute("""
        INSERT INTO profile_function (gov_id, fiscal_year, source, function, amount_thousands)
        SELECT p.gov_id, p.fiscal_year, p.source, m.function, sum(f.amount_thousands)
        FROM profile p
        JOIN finance_line f ON f.gov_id = p.gov_id AND f.fiscal_year = p.fiscal_year
        JOIN function_map m ON m.item_code = f.item_code AND m.in_tax_allocation = 1
        GROUP BY p.gov_id, p.fiscal_year, p.source, m.function
    """)
    conn.execute("DROP TABLE newest")
    return conn.execute("SELECT count(*) FROM profile").fetchone()[0]
