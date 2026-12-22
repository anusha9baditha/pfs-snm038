from flask import Flask,request,render_template,redirect,url_for,flash,session,send_file
from flask_session import Session
from otp import genotp
import flask_excel as excel
from datetime import datetime,timedelta
from stoken import endata
from mysql.connector import (connection)
import os
import re
from io import BytesIO
mydb=connection.MySQLConnection(user='root',host='localhost',password='admin',db='snm038')
print('Mysql connection connected')
from cmail import send_mail
app=Flask(__name__)
excel.init_excel(app)
app.config['SESSION_TYPE']='filesystem'
app.secret_key="COde@123"
Session(app)
@app.route('/',methods=['GET'])
def home():
    return render_template('welcome.html')
@app.route('/register',methods=['GET','POST'])
def register():
    print(request.method)
    print(request.form)
    if request.method=='POST':
        username=request.form.get('username')
        useremail=request.form.get('email')
        userpassword=request.form.get('userpassword')
        useraddress=request.form.get('address')
        #duplicate validation
        server_otp=genotp()
        otp_expiry_time=datetime.now()+timedelta(minutes=5)
        #email automation
        subject='Use the OTP for SNM Verification'
        body=f'Use OTP :{server_otp}'
        send_mail(to=useremail,subject=subject,body=body)
        try:
            cursor=mydb.cursor()
            #validate user
            cursor.execute('select otp,otp_expiry_time,account_status from user where useremail=%s',[useremail])
            user_storeddata=cursor.fetchone() #('O6sM1o','2026-11-30 10:33:32','inactive') or ()
            if user_storeddata:
                if user_storeddata[2]=='active':
                    return 'User already existed'
                if user_storeddata[2]=='inactive' and user_storeddata[1]<datetime.now():
                    cursor.execute('update user set otp=%s,otp_expiry_time=%s,username=%s,userpassword=%s,useraddress=%s where useremail=%s',[server_otp,otp_expiry_time,username,userpassword,useraddress,useremail])
                    mydb.commit()
                    flash('New OTP has been sent to given mail')
                    return redirect(url_for('otpverify',useremail=useremail))
                if user_storeddata[2]=='inactive' and user_storeddata[1]> datetime.now():
                    otp_time=user_storeddata[1]
                    flash(f'OTP need to verify within {otp_time} pls check email ')
                    return redirect(url_for('otpverify',useremail=useremail))
            else:
                cursor.execute('insert into user(username,useremail,userpassword,useraddress,otp,otp_expiry_time,account_status) values(%s,%s,%s,%s,%s,%s,%s)',[username,useremail,userpassword,useraddress,server_otp,otp_expiry_time,'inactive'])
                mydb.commit()
                flash('OTP has been sent to given email')
                return redirect(url_for('otpverify',useremail=useremail))
        except Exception as e:
            print('Insert eroor ',str(e))
            return 'Could not store register details'
    return render_template('register.html')
@app.route('/otpverify/<useremail>',methods=['GET','POST'])
def otpverify(useremail):
    if request.method=='POST':
        userotp=request.form['otp']
        user_otp_time=datetime.now()
        try:
            mydb.ping(reconnect=True)
            cursor=mydb.cursor()
            cursor.execute('select otp,otp_expiry_time,account_status from user where useremail=%s',[useremail])
            registered_data=cursor.fetchone()
            if registered_data:
                if registered_data[2]=='active':
                    flash('User already verified pls login')
                    return ' user already existed login'
                if registered_data[2]=='inactive' and registered_data[1]<user_otp_time:
                    flash('OTP expired pls register again')
                    return redirect(url_for('otpverify',useremail=useremail))
                if registered_data[2]=='inactive' and registered_data[1]>user_otp_time:
                    if registered_data[0]==userotp:
                        cursor.execute('update user set otp=null,otp_expiry_time=null,account_status=%s where useremail=%s',['active',useremail])
                        mydb.commit()
                        flash('user verified successfully')
                        return redirect(url_for('login'))
                    else:
                        flash(f'Invalid otp pls check within {registered_data[1]}')
                        return redirect(url_for('otpverify',useremail=useremail))
            else:
                flash('user Not found')
                return redirect(url_for('otpverify',useremail=useremail))       
        except Exception as e:
            print('Error in otp verify',str(e))
            flash('Could not verify otp')
            return redirect(url_for('otpverify',useremail=useremail))
    return render_template('otp.html')
@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        login_useremail=request.form['email']
        login_userpassword=request.form['password']
        try:
            mydb.ping(reconnect=True)
            cursor=mydb.cursor()
            cursor.execute('select userpassword,account_status from user where useremail=%s',[login_useremail])
            stored_data=cursor.fetchone()
            if stored_data:
                if stored_data[1]=='active':
                    #password validation
                    if stored_data[0]==login_userpassword:
                        print(session)
                        session['user']=login_useremail
                        flash('User login successfull')
                        print(session)
                        return redirect(url_for('dashboard'))
                    else:
                        flash('invalid password')
                        return redirect(url_for('login'))
                if stored_data[1]=='inactive':
                    flash('User Not verified')
                    return redirect(url_for('register'))
            else:
                flash('User not registered')
                return redirect(url_for('register'))
        except Exception as e:
            print('Error in login',str(e))
            flash('Could not verify login')
            return redirect(url_for('login'))                      
    return render_template('login.html')
@app.route('/dashboard',methods=['GET'])
def dashboard():
    return render_template('dashboard.html')
@app.route('/logout',methods=['GET'])
def logout():
    if session.get('user'):
        session.pop('user')
        flash('logout successfull')
        return redirect(url_for('login'))
    else:
        flash('pls login to logout')
        return redirect(url_for('login'))
@app.route('/addnotes',methods=['GET','POST'])
def addnotes():
    if not session.get('user'):
        flash('Pls login first')
        return redirect(url_for('login'))
    if request.method=='POST':
        title=request.form['title']
        desc=request.form['description']
        useremail=session.get('user')
        try:
            mydb.ping(reconnect=True)
            cursor=mydb.cursor(buffered=True)
            cursor.execute('insert into notes(title,description,added_by) values(%s,%s,(select userid from user where useremail=%s))',[title,desc,useremail])
            mydb.commit()
        except Exception as e:
            print(str(e))
            flash('Could add notes',str(e))
            return redirect(url_for('addnotes'))
        else:
            flash('Notes added successfully')
            return redirect(url_for('addnotes'))
        finally:
            if cursor:
                cursor.close()
    return render_template('addnotes.html')
@app.route('/viewallnotes',methods=['GET','POST'])
def viewallnotes():
    if not session.get('user'):
        flash('pls login to view notes')
        return redirect(url_for('login'))
    try:
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select * from notes where added_by=(select userid from user where useremail=%s)',[session.get('user')])
        notes_data=cursor.fetchall()#[()]
    except Exception as e:
        print(str(e))
        flash('could not fetch all notes')
        return redirect(url_for('dashbord'))
    else:
        return render_template('Viewallnotes.html',notes_data=notes_data)
@app.route('/viewsinglenote/<notesid>',methods=['GET'])
def viewsinglenote(notesid):
    if not session.get('user'):
        flash("pls login to view notes")
        return redirect(url_for('login'))
    try:
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select * from notes where added_by=(select userid from user where useremail=%s) and notesid=%s',[session.get('user'),notesid])
        notes_data=cursor.fetchone()
    except Exception as e:
        print(str(e))
        flash('could not fetch notes details')
        return redirect(url_for('dashboard'))
    else:
        return render_template('viewsinglenote.html',notes_data=notes_data)
@app.route('/deletenote/<notesid>',methods=['GET'])
def deletenote(notesid):
    cursor=None
    if not session.get('user'):
        flash('pls login to delete notes')
        return redirect(url_for('login'))
    try:
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('delete from notes where added_by=(select userid from user where useremail=%s) and notesid=%s',[session.get('user'),notesid])
        mydb.commit()
    except Exception as e:
        print(str(e))
        flash('could not fetch note')
        return redirect(url_for('dashboard'))
    else:
        print(f'notes delete successfully{notesid}')
        return redirect(url_for('viewallnotes'))
    finally:
        if cursor:
            cursor.close()
@app.route('/updatenotes/<notesid>',methods=['GET','POST'])
def updatenotes(notesid):
    if not session.get('user'):
        flash('pls login to update notes')
        return redirect(url_for('login'))
    try:
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select * from notes where added_by=(select userid from user where useremail=%s) and notesid=%s',[session.get('user'),notesid])
        notes_data=cursor.fetchone() #(1,'python','programming language',2026-12-09 10:40:24,1),
    except Exception as e:
        print(str(e))
        flash('Could not fetch notes details')
        return redirect(url_for('viewallnotes'))
    else:
        if request.method=='POST':
            updated_title=request.form.get('title')
            updated_desc=request.form.get('description')
            cursor.execute('update notes set title=%s,description=%s where notesid=%s and added_by=(select userid from user where useremail=%s)',[updated_title,updated_desc,notesid,session.get('user')])
            mydb.commit()
            flash('Notes updated successfully')
            return redirect(url_for('viewsinglenote',notesid=notesid))
        return render_template('updatenotes.html',notes_data=notes_data)
@app.route('/uploadfile',methods=['GET','POST'])
def uploadfile():
    if not session.get('user'):
        flash("pls login to Uploadefile")
        return redirect(url_for('login'))
    if request.method=='POST':
        try:
            filedata=request.files.get('Filedata')
            fdata=filedata.read()
            fname=filedata.filename
            mydb.ping(reconnect=True)
            cursor=mydb.cursor(buffered=True)
            cursor.execute('insert into files(filename,filedata,added_by) values(%s,%s,(select userid from user where useremail=%s))',[fname,fdata,session.get('user')])
            mydb.commit()
        except Exception as e:
            print(e)
            flash('could not save file')
            return redirect(url_for('uploadfile'))
        else:
            flash('File uploaded successfully')
            return redirect(url_for('uploadfile'))
    return render_template('uploadfile.html')
@app.route('/viewallfiles',methods=['GET'])
def viewallfiles():
    if not session.get('user'):
        flash('pls login to view notes')
        return redirect(url_for('login'))
    try:
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select * from files where added_by=(select userid from user where useremail=%s)',[session.get('user')])
        files_data=cursor.fetchall()#[()]
    except Exception as e:
        print(str(e))
        flash('could not fetch all Files')
        return redirect(url_for('dashbord'))
    else:
        return render_template('Viewallfiles.html',files_data=files_data)
@app.route('/deletefiles/<filesid>',methods=['GET'])
def deletefiles(filesid):
    cursor=None
    if not session.get('user'):
        flash('pls login to delete notes')
        return redirect(url_for('login'))
    try:
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('delete from files where added_by=(select userid from user where useremail=%s) and filesid=%s',[session.get('user'),filesid])
        mydb.commit()
    except Exception as e:
        print(str(e))
        flash('could not fetch note')
        return redirect(url_for('dashboard'))
    else:
        print(f'notes delete successfully{filesid}')
        return redirect(url_for('viewallfiles'))
    finally:
        if cursor:
            cursor.close()
@app.route('/viewfile/<fileid>',methods=['GET'])
def viewfile(fileid):
    if not session.get('user'):
        flash('pls login to view file')
        return redirect(url_for('login'))
    try:
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select * from files where filesid=%s and added_by=(select userid from user where useremail=%s)',[fileid,session.get('user')])
        file_data=cursor.fetchone()
        print(file_data[1])
        #to create temp data with out using the BytesIo we create the temp files in same folder the hexadecimal data it convert it using this code
        #ext=os.path.splitext(file_data[1])[1]
        #print(ext,'extension of the file')
        #fname=genotp()+ext
        #f=open(fname,'wb')
        #f.write(file_data[2])
        #f.close()
        farray_data=BytesIO(file_data[2])
    except Exception as e:
        print(e)
        flash('could not view the file')
        return redirect(url_for('viewallfiles'))
    else:
        return send_file(farray_data,as_attachment=False,download_name=file_data[1])
@app.route('/downloadfile/<fileid>',methods=['GET'])
def downloadfile(fileid):
    if not session.get('user'):
        flash('pls login to view file')
        return redirect(url_for('login'))
    try:
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select * from files where filesid=%s and added_by=(select userid from user where useremail=%s)',[fileid,session.get('user')])
        file_data=cursor.fetchone()
        print(file_data[1])
        #to create temp data with out using the BytesIo we create the temp files in same folder the hexadecimal data it convert it using this code
        #ext=os.path.splitext(file_data[1])[1]
        #print(ext,'extension of the file')
        #fname=genotp()+ext
        #f=open(fname,'wb')
        #f.write(file_data[2])
        #f.close()
        farray_data=BytesIO(file_data[2])
    except Exception as e:
        print(e)
        flash('could not download the file')
        return redirect(url_for('viewallfiles'))
    else:
        return send_file(farray_data,as_attachment=True,download_name=file_data[1])
@app.route('/getexcel',methods=['GET'])
def getexcel():
    if not session.get('user'):
        flash('pls login to getexcel')
        return redirect(url_for('login'))
    try:
        mydb.ping(reconnect=True)
        cursor=mydb.cursor(buffered=True)
        cursor.execute('select * from notes where added_by=(select userid from user where useremail=%s)',[session.get('user')])
        notes_data=cursor.fetchall()#[()]
        print(notes_data)
    except Exception as e:
        print(str(e))
        flash('could not fetch all notes')
        return redirect(url_for('dashbord'))
    else:
        columns=['Notesid','Title','Description','Created_at']
        array_data=[list(i) for i in notes_data]
        array_data.insert(0,columns)
        print(array_data)
        return excel.make_response_from_array(array_data,'xlsx',file_name='exceldata')
@app.route('/search',methods=['POST'])
def search():
    if not session.get('user'):
        flash('pls login first')
        return redirect(url_for('login'))
    try:
        s_data=request.form.get('searchdata')
        strg=['A-Za-z0-9']
        pattern=re.compile(f'^{strg}',re.IGNORECASE)
        if pattern.match(s_data):
            mydb.ping(reconnect=True)
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select*from notes where added_by=(select userid from user where useremail=%s) and (notesid like %s or title like %s or create_at like %s)',[session.get('user'),s_data+'%',s_data+'%',s_data+'%'])
            search_result=cursor.fetchall()
            cursor.execute('select filesid,filename,created_at from files where added_by=(select userid from user where useremail=%s) and (filesid like %s or filename like %s or created_at  like %s)',[session.get('user'),s_data+'%',s_data+'%',s_data+'%'])
            files_data=cursor.fetchall()
        else:
            flash('Invalid search data')
            return redirect(url_for('dashboard'))
    except Exception as e:
        print(e)
        flash('could not fetch notes data')
        return redirect(url_for('dashboard'))
    else:
        return render_template('searchresult.html',search_result=search_result,files_data=files_data)    
@app.route('/forgotpassword',methods=['GET','POST'])
def forgot():
    if request.method=='POST':
        forgot_email=request.form.get('email')
        try:
            mydb.ping(reconnect=True)
            cursor=mydb.cursor(buffered=True)
            cursor.execute('select account_status from user where useremail=%s',[forgot_email])
            user_data=cursor.fetchone()
            print(user_data)
            if user_data:
                if user_data[0]=='inactive':
                    flash('pls register again and verify email')
                    return redirect(url_for('register'))
                elif user_data[0]=='active':
                    subject=f'Reset Link for SNM Appy'
                    body=f"use the link for forgot password {url_for('resetpassword',user_email=endata(forgot_email),_external=True)}"
                    send_mail(to=forgot_email,subject=subject,body=body)
                    flash('Reset link has been sent to given mail')
                    return redirect(url_for('forgot'))
                else:
                    flash('something went worng')
                    return redirect(url_for('forgot'))
            else:
                flash('User not found pls register')
                return redirect(url_for('register'))
        except Exception as e:
            print(e)
            flash('Cloudnot sent reset Link')
            return redirect(url_for('forgot'))
    return render_template('forgotpassword.html')
@app.route('/resetpassword/<user_email>')
def resetpassword(user_email):
    return render_template('conformpassword.html')

if __name__=="__main__":
    app.run(debug=True,use_reloader=True)