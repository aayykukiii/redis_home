from pydantic import BaseModel


class UserCreat(BaseModel):
    username: str


class UserRead(BaseModel):
    id: int
    username: str


class UserUpdate(BaseModel):
    username: str