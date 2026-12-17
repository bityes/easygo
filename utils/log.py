import os
import logging
from logging.handlers import TimedRotatingFileHandler
from logging.handlers import RotatingFileHandler

# log=Log(log_path='/tmp', log_name='%s.log' % self._id)
# log.init()
#
#


class Log:
    def __init__(self, log_path=None, log_name=None, log_format=None, log_level=None, logger_name=None):
        self._log_path = log_path
        self._log_name = log_name

        self._logger_name = logger_name
        if logger_name is None:
            self._logger_name = 'argo_logger'

        self._logger = logging.getLogger('argo_logger')  #
        self._handler_console = None
        self._handler_file = None

        if log_format is None:
            log_format = '%(asctime)s-%(levelname)s:%(message)s'
        self._log_format = log_format
        self._log_formatter = logging.Formatter(self._log_format)

        if log_level is None:
            log_level = logging.DEBUG
        self.log_level = log_level
        # must set level
        self._logger.setLevel(self.log_level)
        self._handler_file_level = self.log_level
        self._handler_console_level = logging.INFO
        # default
        self.retention_by_time()

    def retention_by_time(self, retention_day=None):
        log_file = os.path.join(self._log_path, '%s.log' % self._log_name)
        if retention_day is None:
            retention_day = 7
        self._handler_file = TimedRotatingFileHandler(log_file, when='midnight', interval=1,
                                                      backupCount=retention_day)  # 每天滚动，保留 7 个备份文件

    def retention_by_size(self, retention_size_m=None, retention_num=None):
        log_file = os.path.join(self._log_path, self._log_name)
        if retention_size_m is None:
            retention_size_m = 5  # 5M
        if retention_num is None:
            retention_num = 2
        self._handler_file = RotatingFileHandler(log_file, maxBytes=1024 * 1024 * retention_size_m,
                                                 backupCount=retention_num)

    def set_level_file(self, level):
        self._handler_file_level = level

    def set_level_console(self, level):
        self._handler_console_level = level

    def enable_console(self):
        self._handler_console = logging.StreamHandler()

    def disable_file(self):
        self._handler_file = None

    def init(self):
        self._log_formatter = logging.Formatter(self._log_format)  # 格式
        if self._handler_console is not None:
            self._handler_console.setLevel(self._handler_console_level)
            self._handler_console.setFormatter(self._log_formatter)
            self._logger.addHandler(self._handler_console)
        if self._handler_file is not None:
            self._handler_file.setLevel(self._handler_file_level)
            self._handler_file.setFormatter(self._log_formatter)
            self._logger.addHandler(self._handler_file)

    def get_logger(self):
        self.init()
        return self._logger

    def get_logger_name(self):
        self.init()
        return self._logger_name
