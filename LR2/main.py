"""Точка входу: консольний застосунок бази даних «Оренда житлової нерухомості»."""
import sys

from app.config import get_conninfo
from app.controller.main_controller import MainController
from app.model.database import Database
from app.model.errors import DatabaseError
from app.view.console_view import ConsoleView


def main() -> int:
    view = ConsoleView()
    db = Database(get_conninfo())
    try:
        db.connect()
    except DatabaseError as exc:
        view.error(exc.message)
        return 1
    try:
        MainController(db, view).run()
    except (KeyboardInterrupt, EOFError):
        print()
        view.message("Роботу завершено.")
    finally:
        db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
