from typing import List, TypeVar, Generic
from sqlalchemy.orm import Query
from app.schemas.common import PaginatedResponse
from app.config import settings
import math

T = TypeVar('T')

def paginate(
    query: Query,
    page: int = 1,
    size: int = None
) -> PaginatedResponse[T]:
    """Paginate a SQLAlchemy query"""
    if size is None:
        size = settings.default_page_size
    
    # Validate parameters
    if page < 1:
        page = 1
    if size < 1:
        size = settings.default_page_size
    if size > settings.max_page_size:
        size = settings.max_page_size
    
    # Get total count
    total = query.count()
    
    # Calculate pagination info
    pages = math.ceil(total / size) if total > 0 else 1
    has_prev = page > 1
    has_next = page < pages
    
    # Get items for current page
    offset = (page - 1) * size
    items = query.offset(offset).limit(size).all()
    
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        size=size,
        pages=pages,
        has_next=has_next,
        has_prev=has_prev
    )
