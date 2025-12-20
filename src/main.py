import asyncio
from src.scrapper import TelegramScrapper


def main():
    scrapper = TelegramScrapper()
    asyncio.run(scrapper.run())


if __name__ == "__main__":
    main()