from fastapi import FastAPI


def register_lifecycle(app: FastAPI) -> None:
    @app.on_event("startup")
    async def startup() -> None:
        pass

    @app.on_event("shutdown")
    async def shutdown() -> None:
        pass
