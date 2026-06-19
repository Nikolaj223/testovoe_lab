from app.main import create_app


def main() -> None:
    app = create_app()
    result = app.state.email_service.dispatch_due(limit=100)
    print(result)


if __name__ == "__main__":
    main()

