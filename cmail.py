import smtplib
from email.message import EmailMessage
def send_mail(to,subject,body):
    try:
        obj=smtplib.SMTP_SSL('smtp.gmail.com',465) #creating an obj for gmail server
        obj.login('nandampushpakumari091@gmail.com','kbka adao lyru iiez')
        msg=EmailMessage()
        msg['FROM']='nandampushpakumari091@gmail.com'
        msg['TO']=to
        msg['SUBJECT']=subject
        msg.set_content(body)
        obj.send_message(msg)
        print('Email sent')
        obj.close()
    except  Exception as e:
        print('ERROR in Email connection',str(e))
        