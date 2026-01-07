# shoutouts/consumers.py
import json
import asyncio
from channels.generic.websocket import AsyncWebsocketConsumer
from channels.db import database_sync_to_async
from django.contrib.auth.models import AnonymousUser
from .models import CallLog, User

class CallConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.call_id = self.scope['url_route']['kwargs']['call_id']
        self.call_group_name = f'call_{self.call_id}'
        
        # Join call group
        await self.channel_layer.group_add(
            self.call_group_name,
            self.channel_name
        )
        
        await self.accept()
        
        # Send join notification
        await self.channel_layer.group_send(
            self.call_group_name,
            {
                'type': 'user_joined',
                'user_id': self.scope['user'].id,
                'username': self.scope['user'].username
            }
        )
        
        print(f"User {self.scope['user'].username} joined call {self.call_id}")
    
    async def disconnect(self, close_code):
        # Leave call group
        await self.channel_layer.group_discard(
            self.call_group_name,
            self.channel_name
        )
        
        # Send leave notification
        await self.channel_layer.group_send(
            self.call_group_name,
            {
                'type': 'user_left',
                'user_id': self.scope['user'].id,
                'username': self.scope['user'].username
            }
        )
        
        print(f"User {self.scope['user'].username} left call {self.call_id}")
    
    async def receive(self, text_data):
        data = json.loads(text_data)
        message_type = data.get('type')
        
        print(f"Received {message_type} in call {self.call_id}")
        
        # Broadcast message to call group
        await self.channel_layer.group_send(
            self.call_group_name,
            {
                'type': 'call_message',
                'message': data,
                'sender': self.scope['user'].id
            }
        )
    
    async def call_message(self, event):
        # Send message to WebSocket
        await self.send(text_data=json.dumps(event['message']))
    
    async def user_joined(self, event):
        # Notify all users that someone joined
        await self.send(text_data=json.dumps({
            'type': 'user_joined',
            'user_id': event['user_id'],
            'username': event['username']
        }))
    
    async def user_left(self, event):
        # Notify all users that someone left
        await self.send(text_data=json.dumps({
            'type': 'user_left',
            'user_id': event['user_id'],
            'username': event['username']
        }))
    
    async def call_answered(self, event):
        await self.send(text_data=json.dumps({
            'type': 'call_answered',
            'call_id': self.call_id
        }))
    
    async def call_ended(self, event):
        await self.send(text_data=json.dumps({
            'type': 'call_ended',
            'call_id': self.call_id
        }))