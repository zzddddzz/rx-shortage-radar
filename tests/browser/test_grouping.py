"""Exercise the static dashboard with synthetic shortage records and no live APIs."""

import unittest
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


SITE = Path(__file__).resolve().parents[2] / "site"
ORIGIN = "https://dashboard.test"


def record(name, company, status, ndc, posted, updated):
    return dict(
        generic_name=name,
        company_name=company,
        status=status,
        package_ndc=ndc,
        initial_posting_date=posted,
        update_date=updated,
    )


class GroupingTest(unittest.TestCase):
    def test_group_counts_and_dates(self):
        records = [
            record("Drug A", "Maker A", "Current", "001", "2025-05-01", "2025-06-01"),
            record("Drug A", "Maker A", "Current", "001", "2025-03-02", "2025-04-01"),
            record("Drug A", "Maker A", "Current", "002", "2025-04-01", "2025-08-03"),
            record("Drug A", "Maker B", "Current", "003", "2025-05-01", "2025-06-01"),
            record("Drug A", "Maker A", "Resolved", "004", "2025-05-01", "2025-06-01"),
            record("Drug B", "Maker A", "Current", "005", "2025-05-01", "2025-06-01"),
        ]
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="chrome")
            page = browser.new_page()
            page.route("**/*", lambda route: route.abort())
            for asset in (
                "index.html",
                "app.js",
                "category-summary.js",
                "styles.css",
                "favicon.svg",
            ):
                page.route(
                    f"{ORIGIN}/{asset}",
                    lambda route: route.fulfill(
                        path=SITE / route.request.url.rsplit("/", 1)[1]
                    ),
                )
            page.route(
                f"{ORIGIN}/data/shortages.json",
                lambda route: route.fulfill(
                    json={
                        "records": records,
                        "summary": {
                            "total_records": len(records),
                            "status_counts": {"Current": 5, "Resolved": 1},
                        },
                    }
                ),
            )
            page.goto(f"{ORIGIN}/index.html")
            results = page.locator("#results-list button")
            expect(results).to_have_count(4)
            grouped = (
                results.filter(has_text="Drug A")
                .filter(has_text="Maker A")
                .filter(has_text="Current")
            )
            expect(grouped).to_contain_text("2 packages / 3 FDA records")
            grouped.click()
            detail = page.locator("#detail-content")
            expect(detail.locator(".detail-subtitle")).to_have_text(
                "2 unique packages across 3 FDA records"
            )
            expect(
                detail.get_by_text("Updated", exact=True).locator("+ dd")
            ).to_have_text("Aug 3, 2025")
            expect(
                detail.get_by_text("Initial posting", exact=True).locator("+ dd")
            ).to_have_text("Mar 2, 2025")

            single = results.filter(has_text="Maker B")
            expect(single).to_contain_text("1 package / 1 FDA record")
            single.click()
            expect(detail.locator(".detail-subtitle")).to_have_text(
                "1 unique package across 1 FDA record"
            )
            browser.close()


if __name__ == "__main__":
    unittest.main()
