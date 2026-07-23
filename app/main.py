import asyncio
import logging

from dotenv import load_dotenv

from .bot import run
from .config import load_settings


def main() -> None:
    load_dotenv()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings = load_settings()
    asyncio.run(run(settings))


if __name__ == "__main__":
    main()
