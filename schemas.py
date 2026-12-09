from pydantic import BaseModel, Field



# --------------------------------------------------
# Request / Response Models
# --------------------------------------------------

class LoginRequest(BaseModel):
    username: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str

class LogoutRequest(BaseModel):
    username: str
    access_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int