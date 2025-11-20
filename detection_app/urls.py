from django.urls import path
from .views import  register,stop_camera,live_camera_feed,process_video_stream,process_video,process_image, render_home,login,approve_user,admin_dashboard,admin_register,admin_login,user_dashboard

urlpatterns = [
    path('', render_home, name='home'),  # Home page
    path('register/', register, name='register'),  # Registration page
    path('login/', login, name='login'),
    path('approve_user/', approve_user, name='approve_user'),
    path('admin_dashboard/', admin_dashboard, name='admin_dashboard'),
    path('adminregister/', admin_register, name='admin_register'),
    path('adminlogin/', admin_login, name='admin_login'),
    path('dashboard/', user_dashboard, name='user_dashboard'),
    path('process_image/', process_image, name='process_image'),
    path('process_video/', process_video, name='process_video'),
    path('process_video_stream/',process_video_stream, name='process_video_stream'),
    path('live_camera_feed/',live_camera_feed, name='live_camera_feed'),
     path('stop_camera/', stop_camera, name='stop_camera'),
]
