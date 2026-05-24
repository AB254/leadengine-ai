from urllib.parse import quote_plus


class LinkedInFinder:
    @staticmethod
    def generate_search_url(business_name: str, city: str, state: str) -> str:
        query = f"{business_name} {city} {state} owner founder CEO"
        return f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(query)}"

    @staticmethod
    def generate_company_search_url(business_name: str) -> str:
        return f"https://www.linkedin.com/search/results/companies/?keywords={quote_plus(business_name)}"

    @staticmethod
    def generate_google_linkedin_url(
        business_name: str, city: str, state: str
    ) -> str:
        query = f'site:linkedin.com/in "{business_name}" "{city}" owner OR founder OR CEO'
        return f"https://www.google.com/search?q={quote_plus(query)}"
