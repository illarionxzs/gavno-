import re


class KazakhstanClassifier:
    def classify(
        self,
        number: str,
        country_code: str = "KZ",
        plate_color: str = None,
        vehicle_type: str = None,
        **kwargs,
    ) -> dict:
        cleaned = re.sub(r"[^A-Z0-9]", "", (number or "").upper())

        # Актуальный стандарт РК: 3 цифры + 2–3 буквы + 2 цифры кода региона (01–17, 20)
        standard_pattern = r"^\d{3}[A-Z]{2,3}(0[1-9]|1[0-7]|20)$"

        if re.fullmatch(standard_pattern, cleaned):
            return {
                "number": cleaned,
                "country_code": country_code or "KZ",
                "country": "Казахстан",
                "type": "passenger",
                "region_code": None,
                "region": None,
            }

        return {
            "number": cleaned,
            "country_code": country_code or "KZ",
            "country": "Казахстан",
            "type": "unknown",
            "region_code": None,
            "region": None,
        }