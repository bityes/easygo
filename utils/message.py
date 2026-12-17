from urllib import request, parse
import time
import os
import json
import hmac
import hashlib
import base64
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import logging

logger = logging.getLogger('argo_logger')


class Message:
    def __init__(self, qw_key=None, ding_access_token=None, ding_secret=None,
                 email_server=None, email_server_port=25, email_sender=None, email_sender_auth_code=None, email_receiver=None):
        self._send_type = None

        self._qw_url = 'https://qyapi.weixin.qq.com/cgi-bin/webhook/send'
        self._qw_key = qw_key

        self._ding_url = 'https://oapi.dingtalk.com/robot/send'
        self._ding_access_token = ding_access_token
        self._ding_secret = ding_secret

        self._email_server = email_server
        self._email_server_port = email_server_port
        self._email_sender = email_sender
        self._email_sender_auth_code = email_sender_auth_code
        self._email_receiver = [email_receiver]
        self._email_msg_sub = None
        self._email_msg_from = None

        # qw
    def set_qw_key(self, qw_key=None):
        self._qw_key = qw_key

    def _send_qw(self, msg=None, send_type=None):
        if send_type == 'qw':
            qw_url = self._qw_url + '?key=' + self._qw_key
            data = {
                "msgtype": "text",
                "text": {
                    "content": msg
                }
            }
            try:
                req = request.Request(qw_url, data=bytes(json.dumps(data), 'utf8'), method='POST')
                req.add_header('Content-Type', 'application/json')
                response = request.urlopen(req)
            except Exception as e:
                logger.error(e)
                return e
            else:
                return response.read().decode()

    # ding
    def set_ding_access_token(self, access_token=None):
        self._ding_access_token = access_token

    def set_ding_secret(self, secret=None):
        self._ding_secret = secret

    @staticmethod
    def _ding_format_text_msg(msg=None):
        data = {"msgtype": "text", "text": {"content": "%s" % msg}}
        return json.dumps(data).encode("utf-8")

    @staticmethod
    def _ding_sign(secret=None):
        timestamp = str(round(time.time() * 1000))
        secret_enc = secret.encode('utf-8')
        string_to_sign = '{}\n{}'.format(timestamp, secret)
        string_to_sign_enc = string_to_sign.encode('utf-8')
        hmac_code = hmac.new(secret_enc, string_to_sign_enc, digestmod=hashlib.sha256).digest()
        sign = parse.quote_plus(base64.b64encode(hmac_code))
        return timestamp, sign

    # access_token + keyword
    def _send_ding_keyword_msg(self, msg=None):
        data = self._ding_format_text_msg(msg)
        try:
            r = request.Request('%s?access_token=%s' % (self._ding_url, self._ding_access_token),
                                data=data, headers={'Content-Type': 'application/json'}, method='POST')
            response = request.urlopen(r)
        except Exception as e:
            logger.error(e)
            return e
        else:
            return response.read().decode()

    # access_token + timestamp + sign(secret)
    def _send_ding_sign_msg(self, msg=None):
        data = self._ding_format_text_msg(msg)
        timestamp, sign = self._ding_sign(self._ding_secret)
        try:
            r = request.Request('%s?access_token=%s&timestamp=%s&sign=%s' % (self._ding_url,
                                self._ding_access_token, timestamp, sign),
                                data=data, headers={'Content-Type': 'application/json'}, method='POST')
            response = request.urlopen(r)
        except Exception as e:
            logger.error(e)
            return e

        else:
            return response.read().decode()

    def _send_ding(self, msg=None, send_type=None):
        if send_type is 'ding':
            res = self._send_ding_sign_msg(msg)
        elif send_type is 'ding_text':
            res = self._send_ding_keyword_msg(msg)
        return res

    def email_format(self, msg_from=None, msg_sub=None):
        self._email_msg_from = msg_from
        self._email_msg_sub = msg_sub

    def email_append_receiver(self, receiver=None):
        self._email_receiver.append(receiver)

    def email_set_receiver_list(self, receiver_list=None):
        if type(receiver_list) is not list:
            logger.error('receiver_list is not list')
        self._email_receiver = receiver_list

    # 消息
    def _send_email(self, msg=None, send_type=None, file=None):
        if send_type == 'email':
            message = MIMEMultipart()
            # message = MIMEText(msg, 'plain', 'utf-8')
            if self._email_msg_sub is None:
                message['Subject'] = self._email_sender
            else:
                message['Subject'] = self._email_msg_sub

            if self._email_msg_from is None:
                message['From'] = self._email_sender
            else:
                message['From'] = '%s <%s>' % (self._email_msg_from, self._email_sender)

            msg_to = ''
            for receiver in self._email_receiver:
                msg_to += receiver + ';'
            message['To'] = msg_to

            message.attach(MIMEText(msg, 'plain'))

            if file is not None:
                with open(file, 'rb') as attachment:
                    part = MIMEBase('application', 'octet-stream')
                    part.set_payload(attachment.read())

                encoders.encode_base64(part)
                part.add_header('Content-Disposition', f"attachment; filename= {os.path.basename(file)}")
                message.attach(part)
            try:
                if self._email_server_port == 25:
                    smtp = smtplib.SMTP(self._email_server, self._email_server_port)
                else:
                    smtp = smtplib.SMTP_SSL(self._email_server, self._email_server_port)
                # smtp.connect(self._email_server, self._email_server_port)
                smtp.login(self._email_sender, self._email_sender_auth_code)
                smtp.sendmail(self._email_sender, self._email_receiver, message.as_string())
            except Exception as e:
                logger.error(e)
                return e
            else:
                return 'send succeed'

    def send(self, msg=None, send_type=None, file=None):
        if send_type in ['qw']:
            return self._send_qw(msg, send_type)
        elif send_type in ['ding', 'ding_text']:
            return self._send_ding(msg, send_type)
        elif send_type in ['email']:
            return self._send_email(msg, send_type, file)


if __name__ == '__main__':
    m = Message(qw_key='',
                ding_access_token='',
                ding_secret='',
                email_server='',
                email_server_port=25,
                email_sender='',
                email_sender_auth_code='',
                email_receiver='')

    m.send('test', 'qw')
    m.send('test', 'ding')
    m.email_set_receiver_list(['xx@qq.com'])
    # m.email_append_receiver('xx@qq.com')
    m.email_format('uat', 'alert')
    m.send('info', 'email')
