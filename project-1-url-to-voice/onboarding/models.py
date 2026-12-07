from pydantic import BaseModel, Field

class Evidence(BaseModel):
    value: str | None = None
    source_url: str | None = None
    quote: str | None = None

class Service(BaseModel):
    name: str
    description: str | None = None
    price: Evidence = Field(default_factory=Evidence)
    duration: str | None = None

class FAQ(BaseModel):
    question: str
    answer: str
    source_url: str | None = None

class BusinessProfile(BaseModel):
    name: str | None = None
    phone: str | None = None
    address: str | None = None
    timezone: str | None = None
    hours: dict[str, str] = Field(default_factory=dict)
    services: list[Service] = Field(default_factory=list)
    policies: list[Evidence] = Field(default_factory=list)
    faqs: list[FAQ] = Field(default_factory=list)
    booking_rules: list[str] = Field(default_factory=list)
    missing_fields: list[str] = Field(default_factory=list)
