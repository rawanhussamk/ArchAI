
import re

from src.catalogue.retrieval import CatalogueRetriever


class DesignBriefRetriever:

    CATEGORY_ALIASES = {
        "table": ["dining table", "dining tables"],
        "coffee table": ["coffee tables"],
        "chair": ["chairs", "dining chair", "dining chairs"],
        "armchair": ["armchairs", "lounge chair", "lounge chairs"],
        "bar stool": ["bar stools", "stool", "stools"],
        "sofa": ["sofas", "couch", "couches"],
        "bed": ["beds"],
        "wardrobe": ["wardrobes"],
    }

    def __init__(self, retriever=None, max_results=5):
        self.retriever = retriever or CatalogueRetriever()
        self.max_results = max_results

        self.available_types = sorted({
            product.get("product_type", "").strip()
            for product in self.retriever.products
            if product.get("product_type")
        })

    @staticmethod
    def normalize(text):
        text = text.lower().strip()
        text = re.sub(r"[^a-z0-9\s]", " ", text)
        return re.sub(r"\s+", " ", text)

    def match_category(self, requirement):
        requirement_text = self.normalize(requirement)
        matches = []

        for product_type in self.available_types:
            category = self.normalize(product_type)
            phrases = [category]

            phrases.extend(
                self.CATEGORY_ALIASES.get(category, [])
            )

            for phrase in phrases:
                phrase = self.normalize(phrase)

                if re.search(
                    rf"\b{re.escape(phrase)}\b",
                    requirement_text
                ):
                    matches.append((len(phrase), product_type))
                    break

        if not matches:
            return None

        matches.sort(reverse=True)
        return matches[0][1]

    def retrieve(self, design_brief):

        retrieved = {}
        unavailable = []
        review_required = []
        unclassified_preferences = []

        # 1. Explicit furniture requirements
        for requirement in design_brief.get(
            "furniture_requirements", []
        ):

            matched_type = self.match_category(requirement)

            if matched_type is None:
                unclassified_preferences.append({
                    "requirement": requirement,
                    "reason": (
                        "This requirement does not identify "
                        "a specific furniture category."
                    )
                })
                continue

            products = self.retriever.retrieve(
                product_type=matched_type,
                max_results=self.max_results
            )

            if products:
                retrieved[requirement] = {
                    "matched_category": matched_type,
                    "products": products
                }
            else:
                unavailable.append({
                    "requirement": requirement,
                    "reason": "No matching products were found."
                })

        # 2. Functional requirements
        for requirement in design_brief.get(
            "functional_requirements", []
        ):

            requirement_text = self.normalize(requirement)

            # Seating requirements
            if "seat" in requirement_text:

                seating_categories = [
                    category
                    for category in ["Chair", "Armchair", "Bar Stool"]
                    if category in self.available_types
                ]

                for category in seating_categories:

                    products = self.retriever.retrieve(
                        product_type=category,
                        max_results=self.max_results
                    )

                    if products:
                        retrieved[
                            f"{requirement} - {category}"
                        ] = {
                            "matched_category": category,
                            "products": products
                        }

                review_required.append({
                    "requirement": requirement,
                    "reason": (
                        "Retrieved products are candidates only. "
                        "Their combined seating capacity must be "
                        "verified before accepting the requirement."
                    )
                })

            # TV requirements
            elif "tv" in requirement_text:

                unavailable.append({
                    "requirement": requirement,
                    "reason": (
                        "The current catalogue does not contain "
                        "a TV unit or media console category."
                    )
                })

        return {
            "retrieved_products": retrieved,
            "unavailable_requirements": unavailable,
            "review_required": review_required,
            "unclassified_preferences": unclassified_preferences,
            "available_catalogue_categories": self.available_types
        }
