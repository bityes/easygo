import argparse
import os
import sys
current_file_path = os.path.split(os.path.realpath(__file__))[0]
sys.path.append(os.path.abspath(os.path.join(current_file_path, '..')))
from utils import base
parser = argparse.ArgumentParser(
    prog='升级',
    usage='预安装',
    description='安装准备')
parser.add_argument('-a', help='save known hosts')
parser.add_argument('-b', help='System test')
parser.add_argument('-streaming', help='备份流')
parser.add_argument('-c', help='创建用户')
parser.add_argument('-d', help='指定配置文件')
args = parser.parse_args()


if __name__ =='__main__':
    #用于保存集权间的kown_host
    if args.a is not None:
        for hostinfo in args.a.split():
            user_ip_port = hostinfo.split(':')
            base.save_known_hosts(user=user_ip_port[0], host=user_ip_port[1], passwd=None,
                                  expect_sends=[[base.CMD_END, 'echo login........']], port=user_ip_port[2])
