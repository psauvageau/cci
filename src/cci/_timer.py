
import time
import logging

_logger = logging.getLogger(__name__)

class Timer:
    def __init__(self)->None:
        self.start_time = time.time()
        self.file_count:int = 0

    def increment_file_count(self)->None:
        self.file_count += 1
        elapsed_time = time.time() - self.start_time

        if self.file_count % 10 ==0:
            _logger.info("Processed %d file(s). Average: %.2f seconds per file", self.file_count, elapsed_time / self.file_count if self.file_count > 0 else 0)
 
