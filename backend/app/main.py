from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.candidates import router as candidates_router
from app.api.conversations import router as conversations_router
from app.api.health import router as health_router
from app.api.resumes import router as resumes_router
from app.config import get_settings


def create_app() -> FastAPI:
    app = FastAPI(title='Agentic Resume API', version='0.1.0')
    settings = get_settings()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_credentials=False,
        allow_methods=['*'],
        allow_headers=['*'],
    )

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, __: RequestValidationError):
        return JSONResponse(status_code=422, content={'detail': {'code': 'VALIDATION_ERROR', 'message': '请求参数不正确，请检查输入。'}})

    app.include_router(health_router)
    app.include_router(candidates_router)
    app.include_router(resumes_router)
    app.include_router(conversations_router)
    return app


app = create_app()
