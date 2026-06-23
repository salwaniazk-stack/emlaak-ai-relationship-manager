from fastapi import FastAPI

from relationship_manager.api.router import api_router
from relationship_manager.core.config import settings
from relationship_manager.core.lifecycle import register_lifecycle
from relationship_manager.integrations.sentry import init_sentry
from relationship_manager.observability.logging import configure_logging


def create_app() -> FastAPI:
    configure_logging()
    init_sentry()

    app = FastAPI(title=settings.app_name, debug=settings.app_debug)
    register_lifecycle(app)
    app.include_router(api_router)
    return app


app = create_app()
