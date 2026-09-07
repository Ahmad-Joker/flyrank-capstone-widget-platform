class SpamService:
    honeypot_field = "website_url"

    def is_spam(self, payload: dict) -> bool:
        value = payload.get(self.honeypot_field)
        return isinstance(value, str) and value.strip() != ""

