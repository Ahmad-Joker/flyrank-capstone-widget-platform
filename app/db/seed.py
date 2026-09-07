from app.db.migrate import run_migrations
from app.repositories.widget_repository import WidgetRepository
from app.schemas.widget import WidgetCreate


def main() -> None:
    run_migrations()
    repo = WidgetRepository()
    widget = repo.create(
        "demo-tenant",
        WidgetCreate(
            type="signup",
            title="Join the FlyRank launch list",
            description="Get a note when new ranking tools ship.",
            button_text="Join",
            fields=[
                {"name": "email", "label": "Email", "type": "email", "required": True},
                {"name": "name", "label": "Name", "type": "text", "required": False},
            ],
            display_options={"theme": "light"},
        ),
    )
    print(f"created demo widget public_id={widget['public_id']}")


if __name__ == "__main__":
    main()

