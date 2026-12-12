import json
from pathlib import Path


class CatalogueRetriever:

    def __init__(self, catalogue_path=None):

        if catalogue_path is None:
            project_root = Path(__file__).resolve().parents[2]

            catalogue_path = (
                project_root
                / "data"
                / "processed"
                / "furniture_catalogue_final.json"
            )

        with open(catalogue_path, "r", encoding="utf-8") as file:
            self.products = json.load(file)

    def retrieve(self, product_type=None, keywords=None, max_results=10):

        keywords = keywords or []
        results = []

        for product in self.products:

            score = 0

            if product_type:
                if product.get("product_type", "").lower() != product_type.lower():
                    continue
                score += 3

            searchable_text = " ".join([
                product.get("name") or "",
                product.get("product_type") or "",
                product.get("article_code") or "",
                str(product.get("specifications") or ""),
                str(product.get("raw_evidence") or "")
            ]).lower()

            for keyword in keywords:
                if keyword.lower() in searchable_text:
                    score += 1

            if score > 0 or (not product_type and not keywords):
                results.append((score, product))

        results.sort(key=lambda item: item[0], reverse=True)

        return [product for score, product in results[:max_results]]
