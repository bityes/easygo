import mysql.connector
import time
from threading import Timer


class MysqlDriver:
    def __init__(self):
        self._cursor = None
        self._cnx = None
        self._period_ping_time = 600
        self._period_ping_enable = False
        self.period_ping_timer = None

    def _period_ping(self):
        if self._period_ping_enable:
            try:
                self._cnx.ping(reconnect=False, attempts=1, delay=0)
            except:
                pass
            self.period_ping_timer = Timer(self._period_ping_time, self._period_ping)
            self.period_ping_timer.start()

    def enable_period_ping(self, period_ping_time=600):
        self._period_ping_time = period_ping_time
        self._period_ping_enable = True
        self._period_ping()

    def disable_period_ping(self):
        if self._period_ping_enable:
            self._period_ping_enable = False
            self.period_ping_timer.cancel()

    def connect(self, user=None, password=None, host=None, port=3306, database=None, dictionary=False, retry=1, delay=0):
        retry_times = 0
        exception = None
        while True:
            if retry_times > retry:
                raise Exception(exception)
            retry_times += 1
            try:
                self._cnx = mysql.connector.connect(user=user, password=password, host=host, port=port, database=database)
            except Exception as e:
                exception = e
                time.sleep(delay)
            else:
                self._cursor = self._cnx.cursor(dictionary=dictionary)
                break

    def _reconnect(self, retry=1, delay=0):
        self._cnx.reconnect(attempts=retry, delay=delay)

    def close(self):
        self.disable_period_ping()
        self._cursor.close()
        self._cnx.close()

    def switch_database(self, database=None):
        self._cnx.database = database

    def query_data(self, sql=None, values=None, retry=1, delay=0):
        retry_times = 0
        exception = None
        while True:
            if retry_times > retry:
                raise Exception(exception)
            retry_times += 1
            try:
                self._cursor.execute(sql, values)
                result = self._cursor.fetchall()
                self._cnx.commit()
            except Exception as e:
                exception = e
                time.sleep(delay)
                self._reconnect(retry, delay)
            else:
                return result

    def execute_sql(self, sql=None, values=None, retry=1, delay=0):
        retry_times = 0
        exception = None
        while True:
            if retry_times > retry:
                raise Exception(exception)
            retry_times += 1
            try:
                self._cursor.execute(sql, values)
                self._cnx.commit()
            except Exception as e:
                exception = e
                time.sleep(delay)
                self._reconnect(retry, delay)
            else:
                break


if __name__ == '__main__':
    "列名使用了关键字如 key 需要加上 `key`避免使用关键字 ，巨坑 会造成 'INSERT INTO tb1 (`key`,value) VALUES (%s,%s)'"
    create_db_a = ("CREATE DATABASE IF NOT EXISTS db_test_a DEFAULT CHARACTER SET 'utf8'")
    create_db_b = ("CREATE DATABASE IF NOT EXISTS db_test_b DEFAULT CHARACTER SET 'utf8'")
    create_table_a = (
        "CREATE TABLE IF NOT EXISTS `tb_test_a` ("
        "  `id` int(11) NOT NULL AUTO_INCREMENT,"
        "  `first` varchar(14) NOT NULL,"
        "  PRIMARY KEY (`id`)"
        ") ENGINE=InnoDB")
    create_table_b = (
        "CREATE TABLE IF NOT EXISTS `tb_test_b` ("
        "  `id` int(11) NOT NULL AUTO_INCREMENT,"
        "  `first` varchar(14) NOT NULL,"
        "  PRIMARY KEY (`id`)"
        ") ENGINE=InnoDB")

    insert_data_a = ("INSERT INTO tb_test_a (first) VALUES ('%s')" % 'data_a')

    insert_data_b = ("INSERT INTO tb_test_b (first) VALUES (%s)")
    insert_values_data_b = ('data_b',)

    m = MysqlDriver()
    #m.connect(user='user', password='password', host='127.0.0.1')
    m.connect(user='remote', password='123456', host='192.168.220.254')
    print('enable_period_ping(5)')
    # keep alive for "Error: MySQL Server has gone away"
    m.enable_period_ping()
    # m.execute_sql('DROP DATABASE db_test_a')
    # m.execute_sql('DROP DATABASE db_test_b')
    # exit()

    # 创建表
    m.execute_sql(create_db_a)
    # 代码切换表
    m.switch_database('db_test_a')
    m.execute_sql(create_table_a)
    m.execute_sql(insert_data_a)

    # 创建表
    m.execute_sql(create_db_b)
    # 命名切换表
    m.execute_sql('USE db_test_b')
    m.execute_sql(create_table_b)
    m.execute_sql(insert_data_b, insert_values_data_b)

    m.switch_database('db_test_a')
    for i in range(3):
        try:
            res = m.query_data('SELECT * FROM tb_test_a')
        except Exception as e:
            print(e)
        else:
            print(res)
        try:
            m.execute_sql("UPDATE tb_test_a SET first='data_a-%d' WHERE id=1" % i)
        except Exception as e:
            print(e)

    m.switch_database('db_test_b')
    for i in range(3):
        try:
            res = m.query_data('SELECT * FROM tb_test_b')
        except Exception as e:
            print(e)
        else:
            print(res)
        try:
            m.execute_sql("UPDATE tb_test_b SET first=%s WHERE id=1", ('data_a-%d' % i,))
        except Exception as e:
            print(e)
    print('close()')
    m.close()
    print('end')
