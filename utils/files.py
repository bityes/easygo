import os
import re
import datetime


# S  1640966400.000 -> Date: 2022-01-01  date_obj
def timestamp2date(timestamp=None):
    return datetime.datetime.fromtimestamp(timestamp).date()


#  Date: 2022-01-01  date_obj -> S 1640966400
def date2timestamp(year=None, month=None, day=None):
    if year is None:
        year = datetime.date.today().year
    if month is None:
        month = datetime.date.today().month
    if day is None:
        day = datetime.date.today().day

    date_obj = datetime.date(year, month, day)
    date_time_obj = datetime.datetime.combine(date_obj, datetime.datetime.min.time())
    return int(date_time_obj.timestamp())


# print(number2date(-2, day=19))
def number2date(number, year=None, month=None, day=None):
    if year is None:
        year = datetime.date.today().year
    if month is None:
        month = datetime.date.today().month
    if day is None:
        day = datetime.date.today().day
    base_date_obj = datetime.date(year, month, day)
    return base_date_obj + datetime.timedelta(days=number)


# date2number(2023, 12, 17)
def date2number(year=None, month=None, day=None, base_year=None, base_month=None, base_day=None):
    if base_year is None:
        base_year = datetime.date.today().year
    if base_month is None:
        base_month = datetime.date.today().month
    if base_day is None:
        base_day = datetime.date.today().day
    return (datetime.date(year, month, day) - datetime.date(base_year, base_month, base_day)).days


def read_dirs(path=None, recursion=False):
    new_root_dirs_files_list = []
    for root, dirs, files in os.walk(path):
        root_dirs_files = dict()
        root_dirs_files['root'] = root
        root_dirs_files['dirs'] = dirs
        root_dirs_files['files'] = files
        new_root_dirs_files_list.append(root_dirs_files)
        if recursion is False:
            break
    return new_root_dirs_files_list


def pattern_match(pattern=None, root_dirs_files_list=None):
    new_root_dirs_files_list = []
    if pattern is not None:
        for root_dirs_files in root_dirs_files_list:
            new_root_dirs_files = dict()
            new_root_dirs_files['root'] = root_dirs_files['root']
            new_dirs = []
            # print(root_dirs_files)
            for dir_ in root_dirs_files['dirs']:
                # print(pattern)
                pattern = pattern
                # print(pattern)
                res = re.search(pattern, dir_)
                if res is not None:
                    new_dirs.append(dir_)

            new_root_dirs_files['dirs'] = new_dirs

            new_files = []
            # print(root_dirs_files)
            for file in root_dirs_files['files']:
                # print(pattern)
                pattern = pattern
                # print(pattern)
                res = re.search(pattern, file)
                if res is not None:
                    new_files.append(file)

            new_root_dirs_files['files'] = new_files

            new_root_dirs_files_list.append(new_root_dirs_files)

    else:
        new_root_dirs_files_list = root_dirs_files_list

    return new_root_dirs_files_list


def date_match(date_range=None, root_dirs_files_list=None):
    new_root_dirs_files_list = []
    if date_range is not None:
        for root_dirs_files in root_dirs_files_list:
            new_root_dirs_files = dict()

            new_root_dirs_files['root'] = root_dirs_files['root']

            new_dirs = []
            # print(root_dirs_files)
            for dir_ in root_dirs_files['dirs']:
                new_dirs.append(dir_)
            new_root_dirs_files['dirs'] = new_dirs

            new_files = []
            # print(root_dirs_files)
            for file in root_dirs_files['files']:
                date_earlier = int(date_range.split(":")[0])
                date_closer = int(date_range.split(":")[1])

                statinfo = os.stat(os.path.join(root_dirs_files['root'], file))
                date = timestamp2date(statinfo.st_mtime)
                number_days = date2number(date.year, date.month, date.day)
                if date_earlier <= number_days <= date_closer:
                    new_files.append(file)
                    # print(root_file, date,  number_days)
            new_root_dirs_files['files'] = new_files

            new_root_dirs_files_list.append(new_root_dirs_files)
    else:
        new_root_dirs_files_list = root_dirs_files_list
    return new_root_dirs_files_list


def number_match(number=None, root_dirs_files_list=None):
    new_root_dirs_files_list = []
    if number is not None:
        for root_dirs_files in root_dirs_files_list:
            new_root_dirs_files = dict()

            new_root_dirs_files['root'] = root_dirs_files['root']

            new_dirs = []
            # print(root_dirs_files)
            for dir_ in root_dirs_files['dirs']:
                # print(pattern)
                new_dirs.append(dir_)
            new_root_dirs_files['dirs'] = new_dirs

            new_files = []
            # print(root_dirs_files)
            root_dirs_files['files'].sort()

            reverse = False
            if number < 0:
                reverse = True
                number = -number

            files_number = len(root_dirs_files['files'])
            reset_number = 0
            if files_number < number:
                reset_number = 0
            else:
                reset_number = files_number - number

            for i in range(reset_number):
                if reverse:
                    new_files.append(root_dirs_files['files'][files_number - 1 - i])  # will be delete backup ...
                else:
                    new_files.append(root_dirs_files['files'][i])  # will be delete backup ...

                # print(number, i)
            new_root_dirs_files['files'] = new_files

            new_root_dirs_files_list.append(new_root_dirs_files)

    else:
        new_root_dirs_files_list = root_dirs_files_list

    return new_root_dirs_files_list

