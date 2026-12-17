import logging
logger = logging.getLogger('argo_logger')  #记录器
from ambari.client import Client
import time

STATE_START='STARTED'
STATE_STOP='INSTALLED'

SERVICE_START = {
            "ServiceInfo": {
                "state": "STARTED"
            }
        }
SERVICE_STOP = {
        "ServiceInfo": {
            "state": "INSTALLED"
        }
    }

COMPONENT_START = {
            "HostRoles": {
                "state": "STARTED"
            }
        }
COMPONENT_STOP = {
        "HostRoles": {
            "state": "INSTALLED"
        }
    }

def ambari_client(url=None,user='admin',passwd='admin'):
    try:
        client = Client(url, user, passwd, footprint=False)
    except Exception as e:
        raise e
    else:
        return client


def ambari_get_hosts(client=None):
    hosts=[]
    for i in client.get('/clusters/mycluster/hosts')['items']:
        hosts.append(i['Hosts']['host_name'])
    return hosts


def ambari_get_hosts_test(client=None):
    hosts=[]

    # for k ,v in client.get('/clusters/mycluster/services/ARK_WEB').items():
    #     print(k,'\n|-----|',v)

    print(client.get('/clusters/mycluster/hosts/ark1.analysys.xyz/host_components')['items'])
    return hosts


def ambari_get_hosts_info(client=None,hostname=''):
    host_info={}
    response = client.get('/clusters/mycluster/hosts/%s'%hostname)['Hosts']
    host_info['cpu_count'] = response['cpu_count']
    host_info['mem'] = response['total_mem']
    host_info['os'] = response['os_family']
    return host_info

def ambari_get_cluster_name(client=None):
    return client.get('/clusters')['items'][0]['Clusters']['cluster_name']

def ambari_get_cluster(client=None):
    return client.get('/clusters/mycluster/services')['items']

#返回注册的服务 如：['AMBARI_METRICS', 'ARK_DATA_API', 'ARK_KUDU', 'ARK_METRICS', 'ARK_STREAMING', 'ARK_WEB', 'HDFS', 'HIVE', 'KAFKA', 'PRESTO', 'RANGER', 'REDIS', 'SDK_RECEIVER', 'ZOOKEEPER']
def ambari_get_services(client=None):
    service=[]
    for i in client.get('/clusters/mycluster/services')['items']:
        service.append(i['ServiceInfo']['service_name'])
    return service

# 获取某台机器上的所有组件
def ambari_get_components(client=None,host=None):
    components=[]
    for i in client.get('/clusters/mycluster/hosts/%s/host_components'%host)['items']:
        components.append(i['HostRoles']['component_name'])
    return components


# 如果组件为空 返回所有机器的组件 否则返回具有改组件的机器列表
def ambari_get_hosts_components(client=None,component=None):
    hosts_components = {}
    cluster_hosts = ambari_get_hosts(client)
    for host in cluster_hosts:
        hosts_components[host] = ambari_get_components(client, host)
    if component is None:
        return hosts_components

    component_hosts = []
    for host,components in hosts_components.items():
        if component in components:
            component_hosts.append(host)
    return component_hosts

# 如果改组件存在则忽略  如果不存在 则创建   如果需要启动 则 start=TURE
def ambari_create_hosts_components(client=None,hosts=None,component=None,start=False):
    data_ServiceComponentInfo={"components": [{"ServiceComponentInfo": {"component_name": "%s"%component}}]}
    data_install = {"Body": {"host_components": [{"HostRoles": {"component_name": "%s" % component}}]}}
    data_init = {"Body": {"HostRoles": {"state": "INSTALLED"}}}
    index = component.rfind('_')
    service_name = component[:index]
    component_exist_hosts = ambari_get_hosts_components(client, component)
    for host in hosts:
        if host not in component_exist_hosts:
            # client.create('/persist',data=data_persist,status_code=202)
            try:
                # 请求服务 ambari 奇怪的逻辑 第一次安装需要请求安装 service 第二次会报错
                client.create('/clusters/mycluster/services?ServiceInfo/service_name=%s' % (service_name),
                              data=data_ServiceComponentInfo)
            except:
                logger.debug("Not first time install %s"%component)
            # 请求安装
            client.create('/clusters/mycluster/hosts?Hosts/host_name=%s' % (host), data=data_install)
            # 请求初始化
            client.put('/clusters/mycluster/hosts/%s/host_components/%s?HostRoles/state=INIT' % (host, component),
                       data=data_init, status_code=202)
        if start is True:
            ambari_hosts_components_start(client,[host],component)

# 如果改组将不存在则忽略  如果存在 先停止该组件 然后 delete
def ambari_delete_hosts_components(client=None,hosts=None,component=None):
    component_exist_hosts=ambari_get_hosts_components(client,component)
    for host in hosts:
        if host in component_exist_hosts:
            ambari_hosts_components_stop(client,[host],component)
            client.delete('/clusters/mycluster/hosts/%s/host_components/%s'%(host,component))
            logger.debug('%s : %s delete succeed'%(host,component))
        else:
            logger.debug('%s : %s not exist not need delete'%(host,component))

# 如果改组将不存在则忽略  如果存在 先停止该组件 然后 delete
def ambari_delete_service(client=None,service=None):
    exist_service=ambari_get_services(client)
    if service in exist_service:
        ambari_services_stop(client,service)
        client.delete('/clusters/mycluster/services/%s'%(service))

def ambari_create_service(client=None,service=None):
    client.create('/clusters/mycluster/services/%s'%(service))

def ambari_get_service_components(client=None,service=None):
    return client.get('/clusters/mycluster/services/%s/components'%service)

def ambari_create_service_components(client=None,service=None,component=None):
    client.create('/clusters/mycluster/services/%s/components/%s'%(service,component))


def ambari_get_services_state(client=None,service=None):
    return client.get('/clusters/mycluster/services/%s?fields=ServiceInfo/state'%(service))['ServiceInfo']['state']

# 这个只能返回一个总统状态 不能展示多个机器的状态
def ambari_get_component_state(client=None,component=None):
    index = component.rfind('_')
    service_name = component[:index]
    return client.get('/clusters/mycluster/services/%s/components/%s?fields=ServiceComponentInfo/state'%(service_name,component))['ServiceComponentInfo']['state']

# 这个能返回指定单个host的状态
def ambari_get_host_component_state(client=None,host=None,component=None):
    return client.get('/clusters/mycluster/hosts/%s/host_components/%s'%(host,component))['HostRoles']['state']

def ambari_services_start(client=None,service=None,timeout=30,retry=5):
    start_time=time.time()
    for i in range(retry):
        if time.time()-start_time>timeout:
            raise Exception('ambari_services api time out')
        try:
            if ambari_get_services_state(client,service) != STATE_START:
                logger.debug('%s start ...' % service)
                client.put('/clusters/mycluster/services/%s'%service,SERVICE_START, 202)
            else:
                logger.debug('%s already started'%service)
                return 0
        except Exception as e:
            logger.debug(e)
            time.sleep(timeout/retry)

# 启动一批组件
def ambari_hosts_components_start(client=None,hosts=None,component=None):
    for host in hosts:
        if ambari_get_host_component_state(client,host,component) != STATE_START:
            client.put('/clusters/mycluster/hosts/%s/host_components/%s' %(host, component), COMPONENT_START, 202)

# 停止一批组件
def ambari_hosts_components_stop(client=None,hosts=None,component=None):
    for host in hosts:
        if ambari_get_host_component_state(client,host,component) != STATE_STOP:
            client.put('/clusters/mycluster/hosts/%s/host_components/%s' %(host, component), COMPONENT_STOP, 202)


def ambari_services_stop(client=None,service=None,timeout=30,retry=5):
    start_time = time.time()
    for i in range(retry):
        if time.time() - start_time > timeout:
            raise Exception('ambari_services api time out')
        try:
            if ambari_get_services_state(client,service) != STATE_STOP:
                logger.debug('%s stop ...' % service)
                client.put('/clusters/mycluster/services/%s'%service,SERVICE_STOP,202)
            else:
                logger.debug('%s already stopped' % service)
                return 0
        except Exception as e:
            logger.debug(e)
            time.sleep(timeout/retry)

def ambari_auto_start_state(client=None):
    print(client.get('/clusters/mycluster/?fields=Clusters/desired_config/cluster_env'))
    print(client.get('/clusters/mycluster/configurations?type=global&tag=HDP-2.6'))

def ambari_auto_start(client=None,auto_start=True):
    if auto_start is True:
        logger.debug('auto start on ...')
        client.put('/clusters/mycluster/?fields=Clusters/desired_configs/cluster-env')
    else:
        logger.debug('auto start off ...')


def ambari_get_configs_latest(ambari_client, config_type=None, config_key=None):
    latest_tag = ambari_get_configs(ambari_client, config_type)
    properties = ambari_get_configs(ambari_client, config_type, latest_tag)
    if config_key is None:
        return properties
    else:
        if config_key in properties:
            return properties[config_key]
        else:
            return None

# type tag 都有读取配置   只写type 返回所有tag 注意不是所有配置  其他抛异常
def ambari_get_configs(client,type=None,tag=None,latest_version=True):
    if type is not None and tag is not None:
        res = client.get('/clusters/mycluster/configurations?type=%s&tag=%s' % (type, tag))
        return res['items'][0]['properties']
    elif type is not None and tag is None:
        if latest_version is True:
            version = 0
            latest_tag = ''
            res = client.get('/clusters/mycluster/configurations?type=%s' % type)
            for item in res['items']:
                if item['version'] > version:
                    latest_tag = item['tag']
            return latest_tag
        else:
            configs=[]
            res = client.get('/clusters/mycluster/configurations?type=%s'%type)
            for item in res['items']:
                configs.append(item['tag'])
            return configs
    elif type is None and tag is None:
        res = client.get('/clusters/mycluster/configurations')
        return res
    else:
        raise Exception('type or tag value error')


# 自动创建 tag ARGO_CONF_V[1..n] 完全覆盖 和 部分修改k-v（默认） 2种方式可选可选
def ambari_set_configs(client, type=None, properties=None, overwrite = False):
    if overwrite is False:
        # 获取type下最新tags的version
        latest_tag=ambari_get_configs(client, type)
        current_properties=ambari_get_configs(client, type, latest_tag)
        for k, v in properties.items():
            current_properties[k] = v
    else:
        current_properties=properties

    data = {'Clusters': {'desired_config':
                             {'type': type,
                              'tag': 'version%d'%(int(time.time()*1000)),
                              'properties': current_properties
                              }
                         }
            }
    client.put('/clusters/mycluster',data,200)


if __name__ == '__main__':
    import os
    import sys
    import time
    argo_go = os.environ.get('ARGO_GO')
    sys.path.append(os.path.join(argo_go, 'common/pycommon'))
    from utils import base
    ambari_host_name = base.config_get_items('/etc/ambari-agent/conf/ambari-agent.ini', 'server', 'hostname')
    print(ambari_host_name)
    url = 'http://%s:8080' % ambari_host_name
    user='admin'
    passwd='admin'
    #passwd = 'analysys_99'
    client = ambari_client(url, user, passwd)
    #print(ambari_get_service_components(client,'ARK_STREAMING'))
    #
    # ambari_create_service(client, 'PRESTO')
    #
    # #print(ambari_get_service_components(client, 'PRESTO'))
    # # print(ambari_get_configs(client,'config.properties'))
    # for conf in confs:
    #     ambari_set_configs(client,conf['file'], {conf['name']:conf['value']})
    # # print(ambari_get_configs(client, 'config.properties'))
    # ambari_create_service_components(client, 'PRESTO', 'PRESTO_COORDINATOR')
    #ambari_delete_service(client, 'PRESTO')
    #ambari_create_hosts_components(client, ['ark1.analysys.xyz'], 'PRESTO_CLI')
    #ambari_get_configs(client)
    ambari_create_hosts_components(client,['ark1.analysys.xyz'],'PRESTO_COORDINATOR',)
    ambari_create_hosts_components(client, ['ark1.analysys.xyz'], 'PRESTO_CLI')
