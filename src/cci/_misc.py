"""
Helper functions
"""
import json
#from pydantic import BaseModel
import pprint
import logging
from typing import Any, Generator, Optional, Type, Iterable
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

_LOG_FORMAT = "%(asctime)s [%(levelname)-8s] %(name)s: %(message)s"



@contextmanager
def init_logging(verbose:bool)->Generator[None, None, None]:
    """
    Context manager to initialize logging for the application.
    Logs to console and to a file in the .logs directory.
    """
    level = logging.DEBUG if verbose else logging.INFO
    
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    
    console_handler = logging.StreamHandler()
    console_handler.setLevel(level)
    console_handler.setFormatter(logging.Formatter(_LOG_FORMAT))
    root_logger.addHandler(console_handler)
    
    logs_dir = Path(".logs")
    logs_dir.mkdir(exist_ok=True)
    
    log_filename = datetime.now().strftime("%Y%m%d_%H%M%S.log")
    log_file = logs_dir / log_filename
    
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(level)
    file_handler.setFormatter(logging.Formatter(_LOG_FORMAT))
    root_logger.addHandler(file_handler)

    silence = ["httpcore",
               "pinecone.client.assistants",
               "httpx"]
    _silence_loggers(silence)

    try:
        yield
    finally:
        for handler in root_logger.handlers[:]:
            handler.close()
            root_logger.removeHandler(handler)


def _silence_loggers(loggers:Iterable[str]) -> None:
    """
    Silence the specified loggers by setting their level to WARNING.
    """
    for logger_name in loggers:
        logger = logging.getLogger(logger_name)
        logger.setLevel(logging.WARNING)


def dbg_log_data(obj:object,
             level:int=logging.DEBUG,
             logger_name:str=__name__)->None:
    """
    Log the given data object at the specified logging level.
    """
    logger = logging.getLogger(logger_name)


    if not logger.isEnabledFor(level):
        return

    data:Any
    #if isinstance(obj, BaseModel):
    #    data = obj.model_dump()
    #else:
    #    data = obj
    data = obj
    

    formatted_data = pprint.pformat(data, indent=4)
    for line in formatted_data.splitlines():
        logger.log(level, line)
