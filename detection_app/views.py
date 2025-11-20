import os
import json
import time
from datetime import timedelta

import cv2
import numpy as np
import torch
from twilio.rest import Client 
from ultralytics import YOLO
from django.conf import settings
from django.utils import timezone
from django.http import JsonResponse, StreamingHttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.shortcuts import redirect, render
from django.contrib import messages
from django.contrib.auth.hashers import make_password, check_password
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from .models import EmergencyAlertSystem, AdminData, UsersTable, RegistrationsTable





def register(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        email = request.POST.get('email')
        phoneno = request.POST.get('phoneno')
        password = request.POST.get('password')
        address = request.POST.get('address')
        details = request.POST.get('details')

       
        if not phoneno.startswith("+91"):
            phoneno = "+91" + phoneno 

      
        hashed_password = make_password(password)

        
        registration = RegistrationsTable(
            name=name,
            email=email,
            phoneno=phoneno, 
            password=hashed_password,  
            address=address,
            details=details
        )
        registration.save()

       
        alert_system = EmergencyAlertSystem(
            sender_email="",  #place your gmail here
            sender_password="",  #place your google app password
            receiver_email=email
        )
        subject = "Registration Successfull – Stay Alert, Stay Safe!"
        message = f"""
        <html>
        <head>
            <style>
                body {{
                    font-family: Arial, sans-serif;
                    background-color: #f4f4f4;
                    text-align: center;
                    padding: 20px;
                }}
                .container {{
                    background: white;
                    padding: 20px;
                    border-radius: 10px;
                    box-shadow: 0 0 10px rgba(0, 0, 0, 0.1);
                    max-width: 450px;
                    margin: auto;
                }}
                h2 {{
                    color: #222;
                }}
                p {{
                    color: #555;
                    font-size: 16px;
                }}
                .highlight {{
                    font-weight: bold;
                    color: #007BFF;
                }}
                .btn {{
                    display: inline-block;
                    padding: 12px 25px;
                    font-size: 16px;
                    font-weight: bold;
                    color: white;
                    background: #007BFF;
                    text-decoration: none;
                    border-radius: 5px;
                    margin-top: 15px;
                    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
                }}
                .btn:hover {{
                    background: #0056b3;
                }}
                .footer {{
                    margin-top: 20px;
                    font-size: 14px;
                    color: #777;
                }}
            </style>
        </head>
       <body>
    <div class="container">
        <h2>Registration Successful</h2>
        <p>Dear <span class="highlight">{name}</span>,</p>
        <p>Your registration has been successfully completed. However, it needs to be verified by the admin before you can access the platform.</p>
        <p>Once approved, you will receive an email confirmation, granting you full access to our <strong>AI-driven real-time violence detection system.</strong></p>
        <p>Our advanced technology, powered by <strong>YOLO11 + GRU</strong>, ensures real-time monitoring and instant alerts, enhancing security in public and private spaces.</p>
        <p class="footer">If you have any questions, feel free to reach out to our support team.<br> Stay safe, stay secure! 🚀</p>
    </div>
</body>
</html>

        """

       
        alert_system.send_email(subject, message)
        
        messages.success(request, 'Successfully registered!')

        return redirect('home')  

    return render_home(request) 


def render_home(request):
    return render(request, 'home.html')


def login(request):
    if request.method == 'POST':
        email = request.POST.get('username')  
        password = request.POST.get('password')

        try:
           
            user = UsersTable.objects.get(email=email)

           
            if check_password(password, user.password):
                request.session['email'] = user.email  
                request.session['user_id'] = user.user_id 
                return redirect('user_dashboard') 
            else:
                messages.error(request, 'Invalid email or password.')

        except UsersTable.DoesNotExist:
            messages.error(request, 'Invalid email or password.') 

    return render(request, 'home.html')  


def user_dashboard(request):
   
    email = request.session.get('email')

   
    user = UsersTable.objects.filter(email=email).first()
    if not user:
        
        return redirect('login')


    processed_video = None

    try:
       
        if user.v_video:
            
            processed_video = user.v_video.replace("/view?usp=sharing", "/preview")
            print(f"Processed video URL: {processed_video}")  
    except Exception as e:
       
        print(f"Error retrieving video URL: {e}")
        processed_video = None


    return render(request, 'user_dashboard.html', {'user': user, 'processed_video': processed_video})


def admin_register(request):
    if request.method == 'POST':
        username = request.POST.get('admin_name')
        email = request.POST.get('email')
        password = request.POST.get('password')

        
        if AdminData.objects.filter(username=username).exists():
            messages.error(request, "Admin name already taken!")
            return redirect('admin_register')

       
        hashed_password = make_password(password)

        
        AdminData.objects.create(username=username, email=email, password=hashed_password)

        messages.success(request, "Admin registered successfully!")
        return redirect('admin_login')

    return render(request, 'admin_registration.html')  


def admin_login(request):
    if request.method == 'POST':
        username = request.POST.get('admin_name')
        password = request.POST.get('password')

        
        try:
            admin_data = AdminData.objects.get(username=username)
            
            if check_password(password, admin_data.password): 
                
                return redirect('admin_dashboard')  
            else:
                messages.error(request, "Invalid admin name or password.")
        except AdminData.DoesNotExist:
            messages.error(request, "Invalid admin name or password.")

        return redirect('admin_login')

    return render(request, 'admin_login.html')


def admin_dashboard(request):
    
    registered_users = RegistrationsTable.objects.all()


    users_on_service = UsersTable.objects.all()

    context = {
        'registered_users': registered_users,
        'users_on_service': users_on_service,
    }
    return render(request, 'admin_dashboard.html', context)


def approve_user(request):
    if request.method == 'POST':
        try:
           
            data = json.loads(request.body)
            slno = data.get('slno')
            camera_name = data.get('camera_name')  

            
            if not slno or not camera_name:
                return JsonResponse({'status': 'error', 'message': 'Missing SLNO or Camera Name.'})

           
            registration = RegistrationsTable.objects.get(slno=slno)

           
            now_utc = timezone.now()
            ist_time = now_utc + timedelta(hours=5, minutes=30)

           
            user = UsersTable(
                name=registration.name,
                email=registration.email,
                phoneno=registration.phoneno,
                password=registration.password,
                details=registration.details,
                service_creation_date=ist_time.replace(tzinfo=None),  
                camera_details=camera_name  
            )
            user.save()

           
            registration.delete()
            
            alert_system = EmergencyAlertSystem(
                sender_email="",  #place your gmail here
                sender_password="",  #place your google app password
                receiver_email=registration.email
            )
            user_name=registration.name
            subject = "Welcome to Violence Detection System – Stay Alert, Stay Safe!"
            message = f"""
            <html>
            <head>
                <style>
                    body {{
                        font-family: Arial, sans-serif;
                        background-color: #f4f4f4;
                        text-align: center;
                        padding: 20px;
                    }}
                    .container {{
                        background: white;
                        padding: 20px;
                        border-radius: 10px;
                        box-shadow: 0 0 10px rgba(0, 0, 0, 0.1);
                        max-width: 450px;
                        margin: auto;
                    }}
                    h2 {{
                        color: #222;
                    }}
                    p {{
                        color: #555;
                        font-size: 16px;
                    }}
                    .highlight {{
                        font-weight: bold;
                        color: #007BFF;
                    }}
                    .btn {{
                        display: inline-block;
                        padding: 12px 25px;
                        font-size: 16px;
                        font-weight: bold;
                        color: white;
                        background: #007BFF;
                        text-decoration: none;
                        border-radius: 5px;
                        margin-top: 15px;
                        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
                    }}
                    .btn:hover {{
                        background: #0056b3;
                    }}
                    .footer {{
                        margin-top: 20px;
                        font-size: 14px;
                        color: #777;
                    }}
                </style>
            </head>
            <body>
                <div class="container">
                    <h2>🎉 Camera Approved: {camera_name} is Now Active!</h2>
                    <p>Dear <span class="highlight">{user_name}</span>,</p>
                    <p>Your camera <strong>"{camera_name}"</strong> has been successfully approved and Now you feed the video footage to detect the hostile behaviour.</p>

                    <p><strong>🔍 Ensuring Safety in Your Selected Area</strong></p>
                    <p>Our advanced system is now operational, offering:</p>
                    <p>✔ <strong>Instant violence detection</strong> powered by <strong>YOLO11 + GRU</strong>.<br>  
                    ✔ <strong>Real-time alerts</strong> for quick response and intervention.<br>  
                    ✔ <strong>Enhanced security</strong> to ensure a safer environment.</p>

                    <a href="http://127.0.0.1:8000/" class="btn">🔍 Access Your Dashboard</a>

                    <p class="footer">If you have any questions, feel free to reach out to our support team.<br>  
                    Stay safe, and thank you for choosing our AI-powered security solution! 🚀</p>
                </div>

            </body>
            </html>

            """

            
            alert_system.send_email(subject, message)
            return JsonResponse({'status': 'success'})
        except RegistrationsTable.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'User not found.'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)})

    return JsonResponse({'status': 'error', 'message': 'Invalid request.'})




def sendAlertMessage(classname,frequency,email):
    
        
           
            
            
            alert_system = EmergencyAlertSystem(
                sender_email="",  #place your gmail here
                sender_password="",  #place your google app password
                receiver_email=email
            )
            user_name="user"
            subject = "Violence Detected"
            message = f"""
            <html>
            <head>
                <style>
                    body {{
                        font-family: Arial, sans-serif;
                        background-color: #f4f4f4;
                        text-align: center;
                        padding: 20px;
                    }}
                    .container {{
                        background: white;
                        padding: 20px;
                        border-radius: 10px;
                        box-shadow: 0 0 10px rgba(0, 0, 0, 0.1);
                        max-width: 450px;
                        margin: auto;
                    }}
                    h2 {{
                        color: #222;
                    }}
                    p {{
                        color: #555;
                        font-size: 16px;
                    }}
                    .highlight {{
                        font-weight: bold;
                        color: #007BFF;
                    }}
                    .btn {{
                        display: inline-block;
                        padding: 12px 25px;
                        font-size: 16px;
                        font-weight: bold;
                        color: white;
                        background: #007BFF;
                        text-decoration: none;
                        border-radius: 5px;
                        margin-top: 15px;
                        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
                    }}
                    .btn:hover {{
                        background: #0056b3;
                    }}
                    .footer {{
                        margin-top: 20px;
                        font-size: 14px;
                        color: #777;
                    }}
                </style>
            </head>
            <body>
                <div class="container">
                    <h2> {classname } detected, so please take action immediately i</h2>
                   
                </div>

            </body>
            </html>

            """

            
            alert_system.send_email(subject, message)
        

    








model_path = os.path.join(settings.MODELS_ROOT, 'best.pt')
model = YOLO(model_path)

DETECTION_THRESHOLD = 1  # Number of detections required to trigger alert
violence_counters = {}   # Dictionary to track counts for each class
alert_triggered = {} 

def detect_objects(frame,email):
    """Run YOLO inference, filter detections, and annotate the frame."""
    
    classes_to_display = ["Fire",  "Gun",   "Smoke",  "Sword",  "Violence"]
    # "Theft mask", "Person","knife","NonViolence"

    min_confidence = 0.5  
    resized_frame = cv2.resize(frame, (640, 480))

    results = model(resized_frame, conf=min_confidence)

    
    result = results[0]

    for class_name in classes_to_display:
        if class_name not in violence_counters:
            violence_counters[class_name] = 0
            alert_triggered[class_name] = False

  
    filtered_boxes = []
    detected_classes = set() 
    for box in result.boxes.data.cpu().numpy():
        x1, y1, x2, y2, confidence, class_id = box
        class_name = model.names[int(class_id)]
        if class_name in classes_to_display:
            filtered_boxes.append(box)
            detected_classes.add(class_name) 

# Update counters for each class
    for class_name in classes_to_display:
        if class_name in detected_classes:
            violence_counters[class_name] += 1  # Increment if detected
            # Check if threshold is reached for this class
            if violence_counters[class_name] >= DETECTION_THRESHOLD and not alert_triggered[class_name]:
                alert_message = f"ALERT: {class_name} detected {DETECTION_THRESHOLD} times!"
                print(alert_message)  # Replace with your alert mechanism (e.g., email, SMS)
                print(email)
                sendAlertMessage(class_name,DETECTION_THRESHOLD,email)
                # Log to file
                with open("violence_alerts.log", "a") as f:
                    f.write(f"{alert_message}\n")
                alert_triggered[class_name] = True
        else:
            violence_counters[class_name] = 0  # Reset if not detected
            alert_triggered[class_name] = False  # Reset alert flag

   
    if filtered_boxes:
        result.boxes.data = torch.tensor(filtered_boxes)
        
    else:
        result.boxes.data = torch.empty((0, 6))  

    # labels=False
    # boxes=dict(color=(255, 0, 0))
    # line_width=2
    annotated_frame = result.plot(labels=False)
    # Draw detected class labels at the top of the frame
    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = 0.6
    font_thickness = 2
    text_color = (255, 255, 255)  # White color
    background_color = (0, 0, 0)  # Black background
    margin = 10  # Margin for text placement


    labels_text = "Detected: " + ", ".join(sorted(detected_classes))
    

    (text_width, text_height), _ = cv2.getTextSize(labels_text, font, font_scale, font_thickness)

    
    cv2.rectangle(annotated_frame, 
                  (margin, margin), 
                  (margin + text_width, margin + text_height + 10), 
                  background_color, -1)

    # Put the text on the frame
    cv2.putText(annotated_frame, labels_text, 
                (margin, margin + text_height + 5), 
                font, font_scale, text_color, font_thickness)

    return annotated_frame

from django.conf import settings

def process_image(request):
    if request.method == 'POST' and request.FILES.get('image'):
        email = request.POST.get('email')
        image_file = request.FILES['image']
        image_path = os.path.join(settings.MEDIA_ROOT,"uploads", image_file.name)
        

        with open(image_path, 'wb+') as destination:
            for chunk in image_file.chunks():
                destination.write(chunk)
        
 
        frame = cv2.imread(image_path)
        annotated_frame = detect_objects(frame,email)
        
    
        output_filename = f"output_{image_file.name}"
        output_path = os.path.join(settings.MEDIA_ROOT,"processed", output_filename)
        cv2.imwrite(output_path, annotated_frame)
        print(f"{settings.MEDIA_URL}{output_filename}")
   
        return JsonResponse({'output_image': f"{settings.MEDIA_URL}processed/{output_filename}"})
    
    return JsonResponse({'error': 'Invalid request'}, status=400)

def process_video(request):
    global video_cap

    if request.method == 'POST' and request.FILES.get('video'):
        email = request.POST.get('email')
        print(email)
        video_file = request.FILES['video']
        video_path = os.path.join(settings.MEDIA_ROOT,"uploads", video_file.name)

      
        with open(video_path, 'wb+') as destination:
            for chunk in video_file.chunks():
                destination.write(chunk)


        video_cap = cv2.VideoCapture(video_path)
        if not video_cap.isOpened():
            return JsonResponse({'error': 'Failed to open video file'}, status=400)

        return JsonResponse({'message': 'Video processing started'}, status=200)

    return JsonResponse({'error': 'Invalid request'}, status=400)

def process_video_stream(request):
    global video_cap

    def generate_frames():
        global video_cap
        frame_count = 0
        skip_frames = 4

        while True:
            ret, frame = video_cap.read()
            if not ret:
                break

       
            frame_count += 1
            if frame_count % skip_frames != 0:
                continue


            resized_frame = cv2.resize(frame, (640, 480))

            email = "purushothamgowda847@gmail.com"
            annotated_frame = detect_objects(resized_frame,email)

            
            _, buffer = cv2.imencode('.jpg', annotated_frame, [cv2.IMWRITE_JPEG_QUALITY, 50])
            frame_bytes = buffer.tobytes()

            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

        
        video_cap.release()

    return StreamingHttpResponse(
        generate_frames(),
        content_type='multipart/x-mixed-replace; boundary=frame'
    )



camera_cap = None

def live_camera_feed(request):
    global camera_cap
    email = request.GET.get('email')

    def generate_frames():
        global camera_cap
        camera_cap = cv2.VideoCapture(0)  
        if not camera_cap.isOpened():
            yield b'--frame\r\nContent-Type: image/jpeg\r\n\r\n'
            return

        while True:
            ret, frame = camera_cap.read()
            if not ret:
                break

           
            annotated_frame = detect_objects(frame,email)
            
            
            _, buffer = cv2.imencode('.jpg', annotated_frame)
            frame_bytes = buffer.tobytes()

            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')

        camera_cap.release()

    return StreamingHttpResponse(
        generate_frames(),
        content_type='multipart/x-mixed-replace; boundary=frame'
    )

def stop_camera(request):
    global camera_cap

    if request.method == 'POST':
        if camera_cap is not None:
            camera_cap.release()  
            camera_cap = None
            print("Camera stopped") 
            return JsonResponse({'message': 'Camera stopped'}, status=200)
        else:
            return JsonResponse({'error': 'Camera is not active'}, status=400)

    return JsonResponse({'error': 'Invalid request'}, status=400)