from __future__ import annotations

from typing import Optional
import yaml
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict

import logging
_logger = logging.getLogger(__name__)


class MetadataSchema(BaseModel):
    model_config = ConfigDict(frozen=True, extra='forbid')

    format_version  : int
    doc_id          : str
    source_url      : str
    pdf_url         : Optional[str] = None
    item_id         : int
    language        : str
    
    court           : str
    collection      : str
    case_name       : str
    neutral_citation: Optional[str] = None
    decision_date   : str
    docket_numbers  : list[str]
    judges          : list[str]
    subjects        : list[str]
    
    retrieved_at: str

    #other_languages: dict[str, str]
    #other_fields: dict[str, str]


    @classmethod
    def load_and_fix(cls, file_name:str|Path)->Optional[MetadataSchema]:
        with open(file_name, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()

        if content.startswith("---"):
            end = content.find("\n---", 3)
            if end != -1:            
                metadata = yaml.safe_load(content[3:end])
                if isinstance(metadata, dict):
                    metadata.pop("other_fields",    None) # Contains only correction notes and not compatible with pinecone
                    metadata.pop("other_languages", None)
                    return cls.model_validate(metadata)
        _logger.warning("No YAML metadata found in file %s", file_name)
        return None

