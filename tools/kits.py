try:
    import argparse
    from prettytable import PrettyTable
    from colorama import Fore, Back, Style
    import os
    import sys
    import time
    import re
    import json
    import logging
    import mysql.connector
    from subprocess import run, PIPE
    argo_home = os.environ.get('HOME')
    argo_go = os.environ.get('ARGO_GO')
    sys.path.append(os.path.join(argo_go, 'common/pycommon'))
    from utils import base
    from utils import mysqldriver
    from utils import cluster
    from utils import amb
    from utils import message
except:
    raise Exception('ENV EROOR')
else:
    pass
logger = logging.getLogger('argo_logger')  #
formatter = logging.Formatter('%(asctime)s-%(levelname)s:%(message)s') #格式
logger.setLevel(logging.DEBUG)  # 级别设置
fh = logging.FileHandler('/tmp/kit.log')  # 日志控制符
fh.setLevel(logging.DEBUG)
ch = logging.StreamHandler() #流控制符
ch.setFormatter('%(asctime)s-%(levelname)s:%(message)s')
ch.setLevel(logging.INFO)
fh.setFormatter(formatter)
ch.setFormatter(formatter)
logger.addHandler(ch)
logger.addHandler(fh)


def run_kits():
    if len(sys.argv) == 1:
        flag = '-h'
    else:
        flag = sys.argv[1]
    if flag == '-h':
        print('''system
project 
kafka
presto
mysql
config
service
message''')
        exit(0)
    kits = Kits()
    if flag == 'system':
        sys.argv.pop(1)
        parser = argparse.ArgumentParser(usage='system')
        parser.add_argument('-repo', help='v5.4 yum  status|start|stop')
        args = parser.parse_args()
        if args.repo is not None:
            kits.system_repo(args.repo)

    if flag == 'project':
        sys.argv.pop(1)
        parser = argparse.ArgumentParser(usage='project')
        parser.add_argument('-l', action='store_const', const=True, help='list project')
        parser.add_argument('-status', action='store_const', const=True, help='show stream status')
        parser.add_argument('-offset', action='store_const', const=True, help='show offset')
        parser.add_argument('-appkey', help='assign appkey')
        parser.add_argument('-start_app', help='start app [appkey|all]')
        parser.add_argument('-stop_app', help='stop app [appkey|all]')
        args = parser.parse_args()
        if args.l is True:
            kits.get_project()
        if args.status is True:
            kits.get_project_stream()
        if args.start_app is not None:
            if args.start_app == 'all':
                appkeys=kits.get_project_appkey()
                kits.start_streaming(appkeys)
            else:
                kits.start_streaming([args.start_app])
        if args.stop_app is not None:
            if args.stop_app == 'all':
                appkeys = kits.get_project_appkey()
                kits.stop_streaming(appkeys)
            else:
                kits.stop_streaming([args.stop_app])

        if args.offset is not None:
            if args.appkey is None:
                appkey_list = kits.get_project_appkey()
            else:
                appkey_list = [args.appkey]
            table = PrettyTable()
            table.field_names = ['appkey', 'kafka_offset', 'streaming_offset', 'not_consume']

            for appkey in appkey_list:
                # first
                project_offset = kits.get_project_offset(appkey)
                # second
                kafka_offset = kits.get_kafka_offset(appkey)
                message_not_consume_count = 0
                for i in range(len(project_offset)):
                    message_not_consume_count += kafka_offset[i] - project_offset[i]
                table.add_row([appkey, str(kafka_offset), str(project_offset), str(message_not_consume_count)])
                    # print('not_consume :', message_not_consume_count, ' appkey:', appkey, 'kafka:', kafka_offset, 'consumed:', project_offset)
            print(table)
    if flag == 'kafka':
        sys.argv.pop(1)
        parser = argparse.ArgumentParser(usage='project')
        parser.add_argument('-topic', action='store_const', const=True, help='list projects topic')
        parser.add_argument('-offset', action='store_const', const=True, help='get topic offset')
        parser.add_argument('-appkey', help='assign appkey')
        parser.add_argument('-kafka_inc_node_prepare', help='kafka_inc_node_prepare broker.id->"0,1,2,..."')
        parser.add_argument('-kafka_inc_node_execute', help='kafka_inc_node_execute  new_topic.conf->new_topic.conf')
        parser.add_argument('-kafka_inc_node_status', help='kafka_inc_node_status new_topic.conf->new_topic.conf')
        args = parser.parse_args()
        if args.topic is True:
            kits.get_kafka_topic()
        if args.offset is True:
            offset = kits.get_kafka_offset(args.appkey)
            print(offset)

    if flag == 'presto':
        sys.argv.pop(1)
        parser = argparse.ArgumentParser(usage='project')
        parser.add_argument('-test', action='store_const', const=True, help='list projects topic')
        parser.add_argument('-table', help='hive ckudu(操作用户数据，删除用户) ')
        args = parser.parse_args()
        if args.table is None:
            args.table = 'hive'
        kits.get_presto(args.table)
    if flag == 'config':
        sys.argv.pop(1)
        parser = argparse.ArgumentParser(usage='config')
        parser.add_argument('-get_data_url', action='store_const', const=True, help='get_data_url')
        parser.add_argument('-set_data_url', help='-set_data_url  + your_data_url')
        parser.add_argument('-ambari_get', help='type: ex:ark-xxx-env')
        parser.add_argument('-ambari_set', help='type: ex:ark-xxx-env')
        parser.add_argument('-key', help='config key')
        parser.add_argument('-value', help='config value')
        # parser.add_argument('-dump', help='type: ex:ark-xxx-env')
        # parser.add_argument('-load', help='type: ex:ark-xxx-env')
        # parser.add_argument('-c', help='dump|load config file  default path: go/files/backup/record.xxx.conf')
        args = parser.parse_args()
        if args.get_data_url is True:
            kits.data_url()
        if args.set_data_url is not None:
            kits.data_url(args.set_data_url)
        if args.ambari_get is not None:
            values = kits.ambari_get_config(args.ambari_get, args.key)
            print(values)
        if args.ambari_set is not None:
            kits.ambari_set_config(args.ambari_set, args.key, args.value)

    if flag == 'service':
        sys.argv.pop(1)
        parser = argparse.ArgumentParser(usage='service')
        parser.add_argument('-start', help='streaming|presto')
        parser.add_argument('-stop',  help='streaming|presto')
        parser.add_argument('-restart', help='streaming|presto')

        args = parser.parse_args()
        service = None
        if args.start is not None:
            if args.start == 'streaming':
                service = 'ARK_STREAMING'
            elif args.start == 'presto':
                service = 'PRESTO'
            if service is not None:
                if kits.start_service(service):
                    print('start %s succeed' % service)
                else:
                    print('start %s failed' % service)

        if args.stop is not None:
            if args.stop == 'streaming':
                service = 'ARK_STREAMING'
            elif args.stop == 'presto':
                service = 'PRESTO'
            if service is not None:
                if kits.stop_service(service):
                    print('stop %s succeed' % service)
                else:
                    print('stop %s failed' % service)

        if args.restart is not None:
            if args.restart == 'streaming':
                service = 'ARK_STREAMING'
            elif args.restart == 'presto':
                service = 'PRESTO'
            if service is not None:
                if kits.stop_service(service):
                    print('stop %s succeed' % service)
                else:
                    print('stop %s failed' % service)
                if kits.start_service(service):
                    print('start %s succeed' % service)
                else:
                    print('start %s failed' % service)
    if flag == 'message':
        sys.argv.pop(1)
        parser = argparse.ArgumentParser(usage='send message')
        parser.add_argument('-msg', help='send meg')
        parser.add_argument('-qw_key', help='-qw_key "" -msg "" ')
        parser.add_argument('-ding_token', help='-ding_token "" -ding_secret "" -msg ""')
        parser.add_argument('-ding_secret', help='ding secret')
        parser.add_argument('-email_server', help='-email_server "smtp.xxx.com" -email_sender "" -email_sender_auth_code "" -email_receiver "" -msg "" ')
        parser.add_argument('-email_server_port', help='email_server_port')
        parser.add_argument('-email_sender', help='email_sender')
        parser.add_argument('-email_sender_auth_code', help='email_sender_auth_code')
        parser.add_argument('-email_receiver', help='email_receiver')
        parser.add_argument('-email_msg_sub', help='email_msg_sub')
        parser.add_argument('-email_msg_from', help='email_msg_from')
        args = parser.parse_args()

        if args.qw_key is not None:
            m = message.Message(qw_key=args.qw_key)
            res = m.send(args.msg, 'qw')
        if args.ding_token is not None:
            m = message.Message(ding_access_token=args.ding_token, ding_secret=args.ding_secret)
            res = m.send(args.msg, 'ding')
        if args.email_server is not None:
            m = message.Message(email_server=args.email_server,
                                email_server_port=args.email_server_port,
                                email_sender=args.email_sender,
                                email_sender_auth_code=args.email_sender_auth_code,
                                email_receiver=args.email_receiver)
            m.email_format(args.email_msg_from, args.email_msg_sub)
            res = m.send(args.msg, 'email')
        print(res)


class Kits:
    def __init__(self):
        self._argo_path = os.path.join(argo_go, 'files/upgrade/argo')
        self._sys_conf_file = os.path.join(argo_go, 'sys/conf')
        self._backup_path = os.path.join(argo_go, 'files/backup')
        self._mysql_root_password = base.config_get_items(self._sys_conf_file, 'CONFIG', 'mysql_password')
        self.mysql = mysqldriver.MysqlDriver()
        self._ambari_client = None
        self._ambari_url = base.config_get_items(self._sys_conf_file, 'CONFIG', 'ambari_url')
        self._ambari_user = base.config_get_items(self._sys_conf_file, 'CONFIG', 'ambari_user')
        self._ambari_password = base.config_get_items(self._sys_conf_file, 'CONFIG', 'ambari_password')
        self._hosts_components = None

    def _check_ambari(self):
        self._ambari_client = amb.ambari_client(self._ambari_url, self._ambari_user, self._ambari_password)
        try:
            amb.ambari_get_hosts(self._ambari_client)
        except Exception as e:
            logger.debug(e)
            logger.info(
                Fore.LIGHTRED_EX + 'Please check ambari server is alive or ambari admin passwd and use -pa to specify password' + Style.RESET_ALL)
            exit()
        else:
            logger.debug('check ambari passed')

    def get_presto(self, table=None):
        self._check_ambari()
        self._hosts_components = amb.ambari_get_hosts_components(self._ambari_client)
        presto_coordinator_hosts = base.get_keys_form_dicts(self._hosts_components, 'PRESTO_COORDINATOR')
        if table not in ['hive', 'kudu']:
            print('--catalog must be  hive or ckudu or arkkafka')
        print("ex: sudo su - streaming  -c 'presto-cli --server %s:8285 --catalog %s'" % (presto_coordinator_hosts[0],table))
        print("ex: show schemas;")
        print("ex: use db_221a9e07522006d7;")
        print("ex: select *  from  db_xx limit 1;")
        print("ex: select *  from  db_xx limit 1;")
        print('ex: update xxx set a="" where id="";')
        print('ex: delete from  xxx where id="";')

    @staticmethod
    def run_cmd(cmd=None, cwd=None):
        res = run(cmd, shell=True, stdin=PIPE, stdout=PIPE, stderr=PIPE, cwd=cwd, universal_newlines=True)
        if res.returncode != 0:
            logger.debug(str(res))
            raise Exception('run cmd failed')
        return res

    def system_repo(self, cmd=None):
        def get_status():
            res_status = base.run_cmd('curl localhost:9381')['stdout']
            if res_status.find('ark-repo') >= 0:
                return True
            else:
                return False
        if cmd == 'status':
            if get_status():
                print('running')
            else:
                print('stopped')
        if cmd == 'start':
            base.run_cmd('cd %s && ./ana-fs -d  >/dev/null 2>&1' % self._argo_path)
            if get_status():
                print('start succeed')
            else:
                print('start failed')
        if cmd == 'stop':
            base.run_cmd('cd %s && ./ana-fs stop' % self._argo_path)
            if get_status():
                print('stop failed')
            else:
                print('stop succeed')


    def get_project(self):
        self.mysql.connect(user='root', password=self._mysql_root_password, host='ark1', database='ark_manager',
                           dictionary=True)
        data = self.mysql.query_data('select A.enterprise_code,A.enterprise_name, B.enterprise_id, B.app_key, B.name, B.status,B.cname,B.create_time from ark_enterprise A left join project B on A.id=B.enterprise_id where B.status="1"  order by create_time')
        self.mysql.close()
        table = PrettyTable()
        keys = data[0].keys()
        table.field_names = ['No'] + list(keys)
        i = 0
        for project in data:
            i += 1
            table.add_row([str(i)] + [v for _, v in project.items()])
        print(table)

    def data_url(self, url=None):
        self.mysql.connect(user='root', password=self._mysql_root_password, host='ark1', database='ark_manager',
                           dictionary=True)
        data = self.mysql.query_data('select config_value from  ark_config_info where  config_key="data_entrance_url"')
        if url is None:
            if len(data) == 0:
                print('empty')
                return
            print(data[0]['config_value'])
        else:
            if len(data) == 0:
                self.mysql.execute_sql('INSERT INTO ark_config_info (config_key,config_value,config_desc) VALUE ("data_entrance_url","%s","data input url")' % url)
                print('[] -> %s' % url)
            else:
                self.mysql.execute_sql('UPDATE ark_config_info SET config_value ="%s" WHERE config_key ="data_entrance_url"' % url)
                print('%s -> %s' % (data[0]['config_value'], url))

    def get_project_appkey(self):
        self.mysql.connect(user='root', password=self._mysql_root_password, host='ark1', database='ark_manager',
                           dictionary=True)
        data = self.mysql.query_data(
            'select app_key from project where status="1" order by create_time')
        self.mysql.close()

        return [cell['app_key'] for cell in data]

    def get_project_offset(self, appkey=None):
        if appkey is None:
            print('appkey is None')
            exit()
        self.mysql.connect(user='root', password=self._mysql_root_password, host='ark1', database='ark_manager',
                           dictionary=True)
        data = self.mysql.query_data('select offset from db_%s.td_kafka_offset where topic="pre_%s"'%(appkey, appkey))
        return [cell['offset'] for cell in data]

    @staticmethod
    def get_project_stream(show=True):
        res = base.run_cmd(
            'sudo su - streaming -c "/opt/soft/streaming/bin/stream_schedule_find_task.sh"')[
            'stdout']
        lines = [line for line in res.split('\n')[-5:] if line != '']

        res=lines[0].split('stopappkey:')
        stopappkeys=[]
        if len(res) == 2:
            stopappkeys=res[1].split()
        res = lines[1].split('waittingappkey:')
        waittingappkeys = []
        if len(res) == 2:
            waittingappkeys = res[1].split()

        res = lines[2].split('runningappkey:')
        runningappkeys = []
        if len(res) == 2:
            runningappkeys = res[1].split()
        if show:
            table = PrettyTable()
            table.field_names = ['No', 'appkey', 'state']
            i = 0
            for appkey in runningappkeys:
                i += 1
                table.add_row([str(i), appkey, Fore.LIGHTGREEN_EX + 'running' + Style.RESET_ALL])
            for appkey in stopappkeys:
                table.add_row([str(i), appkey, Fore.LIGHTRED_EX + 'stop' + Style.RESET_ALL])
            for appkey in waittingappkeys:
                table.add_row([str(i), appkey,  Fore.LIGHTYELLOW_EX + 'waitting' + Style.RESET_ALL])
            print(table)
        return runningappkeys, stopappkeys, waittingappkeys

    @staticmethod
    def get_runningappkey():
        res = base.run_cmd(
            'sudo su - streaming -c "/opt/soft/streaming/bin/stream_schedule_find_task.sh | grep runningappkey"')[
            'stdout']
        try:
            res = res.split(':')[1]
        except:
            return []
        else:
            res = res.split()
            return res

    @staticmethod
    def get_stopappkey():
        res = base.run_cmd('sudo su - streaming -c "/opt/soft/streaming/bin/stream_schedule_find_task.sh | grep stopappkey"')[
            'stdout']
        try:
            res = res.split(':')[1]
        except:
            return []
        else:
            res = res.split()
            return res

    def stop_streaming(self, keys=None, timeout=60):
        stopappkeys = self.get_stopappkey()
        for key in keys:
            if key not in stopappkeys:
                base.run_cmd('sudo su - streaming -c "/opt/soft/streaming/bin/switch_streaming.sh stop %s"' % key)
            else:
                logger.info(Fore.LIGHTGREEN_EX + 'streaming already stoped:%s' % key + Style.RESET_ALL)
                continue
            start_time = time.time()
            while True:
                if time.time() - start_time > timeout:
                    logger.warning(Fore.LIGHTYELLOW_EX + 'stop streaming time out:%s' % key + Style.RESET_ALL)
                stopappkeys = self.get_stopappkey()
                if key in stopappkeys:
                    logger.info(Fore.LIGHTGREEN_EX + 'stop streaming succeed:%s' % key + Style.RESET_ALL)
                    break

    def start_streaming(self, keys=None, timeout=60):
        runningappkey = self.get_runningappkey()
        for key in keys:
            if key not in runningappkey:
                base.run_cmd('sudo su - streaming -c "/opt/soft/streaming/bin/switch_streaming.sh start %s"' % key)
            else:
                logger.info(Fore.LIGHTGREEN_EX + 'streaming already started:%s' % key + Style.RESET_ALL)
                continue
            start_time = time.time()
            while True:
                if time.time() - start_time > timeout:
                    logger.warning(Fore.LIGHTYELLOW_EX + 'start streaming time out:%s' % key + Style.RESET_ALL)
                runningappkey = self.get_runningappkey()
                if key in runningappkey:
                    logger.info(Fore.LIGHTGREEN_EX + 'start streaming succeed:%s' % key + Style.RESET_ALL)
                    break

    def get_kafka_topic(self):
        topic_dict={}
        valid_app_keys = self.get_project_appkey()
        res = base.run_cmd('/usr/hdp/current/kafka-broker/bin/kafka-topics.sh --list --zookeeper ark1:2181/kafka')
        if res['rc'] != 0:
            print(res['stderr'])
            return
        lines = res['stdout'].split('\n')
        for line in lines:
            appkey=line.split('_')[-1]
            if appkey in valid_app_keys:
                if appkey not in topic_dict:
                    topic_dict[appkey] = []
                topic_dict[appkey].append(line)

        print(topic_dict)
        return

    def get_kafka_offset(self, appkey=None):
        res=base.run_cmd('/usr/hdp/current/kafka-broker/bin/kafka-run-class.sh kafka.tools.GetOffsetShell --broker-list ark1:9092  --topic pre_%s --time -1' %appkey)
        offset_list = [[int(x.split(':')[1]), int(x.split(':')[2])] for x in res['stdout'].split('\n') if x.find('pre_%s'% appkey) == 0]
        offset_dict = {}
        for offset in offset_list:
            offset_dict[offset[0]] = offset[1]
        return [offset_dict[i] for i in range(len(offset_list))]

    def start_service(self, service):
        if self._ambari_client is None:
            self._check_ambari()
        exist_services = amb.ambari_get_services(self._ambari_client)
        if service not in exist_services:
            return False
        try:
            amb.ambari_services_start(self._ambari_client, service, 180)
        except:
            return False
        else:
            return True

    def stop_service(self, service):
        if self._ambari_client is None:
            self._check_ambari()
        exist_services = amb.ambari_get_services(self._ambari_client)
        if service not in exist_services:
            return False
        try:
            amb.ambari_services_stop(self._ambari_client, service, 180)
        except:
            return False
        else:
            return True

    def ambari_get_config(self, config_type=None, config_key=None):
        if self._ambari_client is None:
            self._check_ambari()
        properties = amb.ambari_get_configs_latest(self._ambari_client, config_type, config_key)
        return properties

    def ambari_set_config(self, config_type=None, config_key=None, config_value=None):
        if self._ambari_client is None:
            self._check_ambari()
        amb.ambari_set_configs(self._ambari_client, config_type, {config_key: config_value})


if __name__ == '__main__':
    run_kits()


