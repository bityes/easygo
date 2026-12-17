import json
import logging


class Recorder:
    def __init__(self, record_file, max_line=100, logger=None, logger_name=None):
        self._record_file = record_file
        self._max_line = max_line
        self._flag_log_enable = False
        self._logger = None
        if logger is not None:
            self._logger = logger
        elif logger_name is not None:
            self._logger = logging.getLogger(logger_name)
        if self._logger is not None:
            self._flag_log_enable = True

    def update(self):
        # not update
        if self._max_line <= 0:
            return
        with open(self._record_file, 'r') as fd:
            lines = fd.readlines()
        if len(lines) > self._max_line * 2:
            lines = lines[-(self._max_line+1): -1]
            with open(self._record_file, 'w') as fd:
                fd.writelines(lines)

    def write(self, data):
        sss = json.dumps(data)
        sss += '\n'
        with open(self._record_file, 'a') as fd:
            fd.write(sss)
        self.update()

    def read(self, clo=None, limit=None):
        res = []
        with open(self._record_file, 'r') as fd:
            lines = fd.read().split('\n')
            limit_index = 0
            if len(lines) > limit:
                limit_index = len(lines) - limit
            # print(len(lines), limit_index)
            count = 0
            for line in lines:
                count += 1
                if line is '':
                    continue
                if limit is not None:
                    # print(count)
                    if count < limit_index:
                        continue
                try:
                    line_map = json.loads(line)
                except Exception as e:
                    if self._flag_log_enable:
                        self._logger.debug(e)
                    continue
                if clo is not None:
                    if clo in line_map:
                        res.append(line_map[clo])
                else:
                    res.append(line_map)

        return res


class FIFO:
    def __init__(self, fifo_len=None):
        self._fifo_buf = [0 for _ in range(fifo_len)]
        self._fifo_len = fifo_len
        self._fifo_index = 0
        self._fifo_full = False

    def fifo_in(self, data):
        self._fifo_buf[self._fifo_index] = data
        self._fifo_index += 1
        if self._fifo_index > self._fifo_len - 1:
            self._fifo_index = 0
            self._fifo_full = True

    def fifo_all(self):
        if self._fifo_full is False:
            return self._fifo_buf
        else:
            return self._fifo_buf[self._fifo_index: self._fifo_len] + self._fifo_buf[0:self._fifo_index]

    def fifo_average(self):
        data_sum = 0
        for x in self.fifo_all():
            data_sum += x
        return data_sum/self._fifo_len
