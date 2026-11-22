"""
Contains functions to interact with a Pinecone assistant, including submitting files,
listing documents, and checking for existing files.

"""
import logging
import os
import re
from pathlib import Path
from typing import Generator, Iterable, Optional, Any, cast, Final


import yaml
import pinecone


from ._timer import Timer

from ._metadata import MetadataSchema
from ._files import get_file_id, get_document_files, get_sorted_document_files

_logger = logging.getLogger(__name__)

_JSON = dict[str, Any]


_KEY_FILE_DAN_PERSONAL :Final[str] = "pinecone_api_key.txt"
_KEY_FILE_DAN_ORG      :Final[str] = "pinecone_dan_api_key.txt"

_KEY_FILE           :Final[str] = _KEY_FILE_DAN_ORG
#_KEY_FILE           :Final[str] = _KEY_FILE_DAN_PERSONAL

_ASSISTANT_NAME     :Final[str] = "cci"

_MCP = "https://prod-1-data.ke.pinecone.io/mcp/assistants/cci"

_LUDICROUSLY_HIGH_MAX_FILES = 10000000

_MAX = 995




def submit_file(file_name:str)->None:    
    pc = pinecone.Pinecone(api_key=_get_api_key())
    _logger.info(f"Submitting file {file_name}")

    assistant = _find_assistants(pc, _ASSISTANT_NAME)
    if not assistant:
        raise RuntimeError(f"Assistant {_ASSISTANT_NAME} not found")
    
    path = Path(file_name)
    if path.is_dir():
        _batch_upload_files(pc, assistant.name, get_document_files(path), max_files=_MAX, sorted=True)
    else:
        _upload_file(pc, path, assistant.name)
    


def list_files() -> list[pinecone.AssistantFileModel]:
    """
    Connect to Pinecone and return all the documents of the assistant
    """
    pc = pinecone.Pinecone(api_key=_get_api_key())
    return _list_files(pc, _ASSISTANT_NAME)
    



def remove_file(file_id: str) -> None:
    """
    Permanently delete a file from the assistant, given its id, e.g. 521584-en.

    Blocks until Pinecone has finished deleting it.
    Raise pinecone.NotFoundError if the assistant has no document with this id.
    """
    pc = pinecone.Pinecone(api_key=_get_api_key())
    _logger.info("Removing %s from assistant %s", file_id, _ASSISTANT_NAME)
    pc.assistants.delete_file(assistant_name=_ASSISTANT_NAME, file_id=file_id)


def _batch_upload_files(pc: pinecone.Pinecone, 
                       assistant_name: str, 
                       files: Iterable[Path], 
                       sorted: bool = True,
                       max_files: int = _LUDICROUSLY_HIGH_MAX_FILES) -> None:
    """
    Upload the files that the assistant does not have yet.

    The ids already in the assistant are listed once at the start, so each file
    is checked against that set instead of with one request per file.
    """
    existing_ids = {file.id for file in _list_files(pc, assistant_name)}
    _logger.info("Assistant %s already has %d file(s)", assistant_name, len(existing_ids))

    count = len(existing_ids)
    _logger.info("Starting batch upload. Current count: %d", count)

    timer = Timer()

    file_source: Iterable[Path] = files
    if sorted:
        file_source = get_sorted_document_files(files)


    for file in file_source:
        file_id = get_file_id(file)
        if file_id in existing_ids:
            _logger.info("Skipping %s: %s is already in assistant %s", file, file_id, assistant_name)
            continue
       
        # Already checked against the set: overwrite=True avoids checking again.
        _upload_file(pc, file, assistant_name, overwrite=True)
        existing_ids.add(file_id)
        timer.increment_file_count()
        count += 1
        if count >= max_files:
            _logger.info("Reached max_files limit: %d", max_files)
            break


def _upload_file(
    pc: pinecone.Pinecone,
    file_path: Path,
    assistant_name: str = _ASSISTANT_NAME,
    overwrite:bool = False
) -> Optional[pinecone.AssistantFileModel]:
    """
    Upload a document to a Pinecone assistant.

    The file id is derived from the file name, so submitting the same document
    again replaces the previous version instead of adding a duplicate.
    Blocks until Pinecone has finished processing the file.
    """
    file_id = get_file_id(file_path)
    if not overwrite:
        if _check_file_exists(pc, file_id, assistant_name):
            _logger.debug("File %s already exists in assistant %s", file_id, assistant_name)
            return None
    
    metadata = MetadataSchema.load_and_fix(str(file_path))
    if metadata is None:
        return None
        
    
    _logger.info("Uploading %s to assistant %s as %s", file_path, assistant_name, file_id)

    return pc.assistants.upload_file(
        assistant_name=assistant_name,
        file_path=str(file_path),
        file_id=file_id,
        metadata = metadata.model_dump(mode="json", exclude_none=True)
    )


def _check_file_exists(
    pc: pinecone.Pinecone,
    file_id: str,
    assistant_name: str = _ASSISTANT_NAME,
) -> bool:
    """
    Return True if the assistant already has a file with this id, e.g. 521584-en.

    Any file found counts, whatever its status ("Processing", "Available",
    "ProcessingFailed"...).
    """
    try:
        file = pc.assistants.describe_file(assistant_name=assistant_name, file_id=file_id)
    except pinecone.NotFoundError:
        _logger.debug("File %s not found in assistant %s", file_id, assistant_name)
        return False
    _logger.debug("File %s found in assistant %s (%s)", file_id, assistant_name, file.status)
    return True


def _list_files(
    pc: pinecone.Pinecone,
    assistant_name: str = _ASSISTANT_NAME,
) -> list[pinecone.AssistantFileModel]:
    """
    Return all the files of the assistant (id, name, status...).

    The paginated listing is fetched in full. Pinecone leaves out a
    "ProcessingFailed" file once it is old enough; check_file_exists still finds it.
    """
    files = pc.assistants.list_files(assistant_name=assistant_name).to_list()
    _logger.debug("Found %d file(s) in assistant %s", len(files), assistant_name)
    return files







    

def _find_assistants(pc: pinecone.Pinecone, assistant_name: str) -> pinecone.AssistantModel | None:
    """
    Query the Pinecone API and return all the assistants of the project.

    The paginated listing is fetched in full.
    """
    
    assistants = pc.assistants.list().to_list()
    _logger.debug("Found %d Pinecone assistant(s)", len(assistants))
    for assistant in assistants:
        if assistant.name == assistant_name:
            _logger.debug(f"Found assistant: {assistant}")
            return assistant
    return None





def _get_api_key()->str:
    path = os.path.join(os.environ["USERPROFILE"], _KEY_FILE)
    with open(path, "r") as f:
        return f.read().strip()
    

