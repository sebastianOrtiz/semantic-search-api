"""
Shared Pydantic building blocks used across all feature schemas.

All API responses use camelCase field names so they integrate naturally with
the Angular dashboard and Next.js portfolio frontend without any client-side
transformation layer.
"""

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    """
    Base model that serialises field names as camelCase.

    ``alias_generator=to_camel`` converts ``snake_case`` Python attributes to
    ``camelCase`` when serialising to JSON and when parsing incoming JSON
    bodies.  ``populate_by_name=True`` keeps both names valid for construction
    (useful in tests and internal code).  ``from_attributes=True`` enables
    creating schema instances directly from ORM model instances.
    """

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )
