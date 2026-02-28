from __future__ import annotations

import requests
from flask import request

from utils.jwt_manager import require_auth
from utils.response import fail, ok


class YouTubeController:
    # YouTube Data API v3 base URL
    YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"

    @staticmethod
    def verify_subscription():
        """
        Verify if authenticated user is subscribed to a specific YouTube channel.
        
        Request body:
        {
            "access_token": "google_access_token",
            "channel_id": "UCxxxxx"  # Target channel ID
        }
        
        Returns:
        {
            "status": true,
            "data": {
                "subscribed": true/false
            }
        }
        """
        user_id = require_auth(request)
        body = request.get_json(silent=True) or {}
        
        access_token = body.get("access_token")
        channel_id = body.get("channel_id")
        
        if not access_token:
            return fail("access_token is required", http_code=400)
        if not channel_id:
            return fail("channel_id is required", http_code=400)
        
        try:
            # Call YouTube Data API v3 to check subscription
            subscribed = YouTubeController._check_subscription(
                access_token=access_token,
                channel_id=channel_id,
            )
            
            return ok(
                "Subscription status checked",
                {"subscribed": subscribed}
            )
        except Exception as e:
            return fail(f"Failed to verify subscription: {str(e)}", http_code=500)

    @staticmethod
    def _check_subscription(*, access_token: str, channel_id: str) -> bool:
        """
        Check if user (identified by access_token) is subscribed to channel_id.
        
        Uses YouTube Data API v3 subscriptions.list endpoint:
        GET https://www.googleapis.com/youtube/v3/subscriptions
        
        Parameters:
        - mine=true: Get subscriptions for authenticated user
        - part=snippet: Get subscription details
        - forChannelId: Filter by specific channel ID
        
        Returns True if subscribed, False otherwise.
        """
        url = f"{YouTubeController.YOUTUBE_API_BASE}/subscriptions"
        
        params = {
            "mine": "true",
            "part": "snippet",
            "forChannelId": channel_id,
            "maxResults": 1,
        }
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
        }
        
        try:
            response = requests.get(url, params=params, headers=headers, timeout=10)
            
            # Handle API errors
            if response.status_code == 401:
                raise Exception("Invalid or expired access token")
            if response.status_code == 403:
                raise Exception("YouTube API access denied. Check API quota and permissions.")
            if response.status_code != 200:
                raise Exception(f"YouTube API error: {response.status_code} - {response.text}")
            
            data = response.json()
            
            # Check if items exist (user is subscribed)
            items = data.get("items", [])
            if not items:
                return False
            
            # Verify the subscription is for the correct channel
            for item in items:
                snippet = item.get("snippet", {})
                resource_id = snippet.get("resourceId", {})
                subscribed_channel_id = resource_id.get("channelId")
                
                if subscribed_channel_id == channel_id:
                    return True
            
            return False
            
        except requests.exceptions.RequestException as e:
            raise Exception(f"Network error: {str(e)}")
        except Exception as e:
            raise Exception(f"Error checking subscription: {str(e)}")
