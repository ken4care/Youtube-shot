import unittest
from unittest.mock import patch, MagicMock
import sys
import os

# Assuming upload_short.py is in the same directory as this test file.
# We import it as a module to access its functions and global variables.
import upload_short
from googleapiclient.errors import HttpError # Required for error testing

class TestUploadShort(unittest.TestCase):

    @patch('upload_short.Credentials')
    @patch('upload_short.build')
    @patch('upload_short.MediaFileUpload')
    @patch('builtins.print')
    def test_successful_upload(self, mock_print, mock_media_file_upload, mock_build, mock_credentials):
        """
        Tests the successful upload scenario, mocking all external interactions.
        """
        # 1. Setup Mocks
        # Mock successful loading of credentials
        mock_creds_instance = MagicMock()
        mock_credentials.from_authorized_user_file.return_value = mock_creds_instance

        # Mock the YouTube API service
        mock_youtube_service = MagicMock()
        mock_build.return_value = mock_youtube_service

        # Mock the insert request (youtube.videos().insert())
        mock_insert_request = MagicMock()
        mock_youtube_service.videos.return_value.insert.return_value = mock_insert_request

        # Simulate the chunked upload process: 2 progress updates, then final response
        mock_insert_request.next_chunk.side_effect = [
            (MagicMock(progress=lambda: 0.5), None), # First chunk, 50% uploaded
            (MagicMock(progress=lambda: 1.0), None), # Second chunk, 100% uploaded
            (None, {'id': 'test_video_id'})          # Final response with video ID
        ]

        # 2. Call the function under test
        upload_short.main()

        # 3. Assertions
        # Verify credentials were loaded
        mock_credentials.from_authorized_user_file.assert_called_once_with(upload_short.TOKEN_FILE)
        # Verify YouTube service was built
        mock_build.assert_called_once_with('youtube', 'v3', credentials=mock_creds_instance)
        # Verify MediaFileUpload was initialized
        mock_media_file_upload.assert_called_once_with(
            upload_short.VIDEO_FILE,
            chunksize=-1,
            resumable=True
        )

        # Construct the expected body that would be sent to the YouTube API
        expected_body = {
            'snippet': {
                'title': upload_short.TITLE,
                'description': upload_short.DESCRIPTION,
                'tags': upload_short.TAGS,
                'categoryId': upload_short.CATEGORY_ID
            },
            'status': {
                'privacyStatus': upload_short.PRIVACY,
                'selfDeclaredMadeForKids': False,
            }
        }
        # Explicitly assert that 'publishAt' is NOT in the status (as it's commented out in the script)
        self.assertNotIn('publishAt', expected_body['status'])

        # Verify youtube.videos().insert was called with the correct parameters
        mock_youtube_service.videos.return_value.insert.assert_called_once_with(
            part='snippet,status',
            body=expected_body,
            media_body=mock_media_file_upload.return_value # Should be the mocked MediaFileUpload instance
        )

        # Verify next_chunk was called three times (two for progress, one for final response)
        self.assertEqual(mock_insert_request.next_chunk.call_count, 3)

        # Verify all expected print statements were called
        mock_print.assert_any_call("Uploading Short...")
        mock_print.assert_any_call("Uploaded 50%")
        mock_print.assert_any_call("Uploaded 100%")
        mock_print.assert_any_call("✅ Upload successful!")
        mock_print.assert_any_call(f"Video ID: test_video_id")
        mock_print.assert_any_call(f"Watch it here: https://youtu.be/test_video_id")


    @patch('upload_short.Credentials')
    @patch('upload_short.build')
    @patch('upload_short.MediaFileUpload')
    @patch('builtins.print')
    def test_upload_http_error(self, mock_print, mock_media_file_upload, mock_build, mock_credentials):
        """
        Tests error handling when an HttpError occurs during upload.
        """
        # Setup mocks for successful credential/service loading
        mock_credentials.from_authorized_user_file.return_value = MagicMock()
        mock_youtube_service = MagicMock()
        mock_build.return_value = mock_youtube_service
        mock_insert_request = MagicMock()
        mock_youtube_service.videos.return_value.insert.return_value = mock_insert_request

        # Simulate an HttpError during the first next_chunk call
        mock_insert_request.next_chunk.side_effect = HttpError(MagicMock(status=403), b'{"error": "Forbidden"}')

        # Expect an HttpError to be raised
        with self.assertRaises(HttpError) as cm:
            upload_short.main()

        # Verify the HttpError details
        self.assertEqual(cm.exception.resp.status, 403)
        self.assertIn(b'Forbidden', cm.exception.content)

        # Verify that "Uploading Short..." was printed
        mock_print.assert_any_call("Uploading Short...")
        # Verify that no progress or success messages were printed after the error
        for call_args in mock_print.call_args_list:
            if call_args.args and "Uploaded" in call_args.args[0] and call_args.args[0] != "Uploading Short...":
                self.fail(f"Unexpected print call: {call_args.args[0]}")
            if call_args.args and "Upload successful!" in call_args.args[0]:
                self.fail(f"Unexpected print call: {call_args.args[0]}")
        
        # Verify next_chunk was called at least once before the error
        mock_insert_request.next_chunk.assert_called_once()


    @patch('upload_short.Credentials')
    @patch('builtins.print')
    def test_token_file_not_found(self, mock_print, mock_credentials):
        """
        Tests error handling when the TOKEN_FILE is not found.
        """
        # Simulate FileNotFoundError when trying to load credentials
        mock_credentials.from_authorized_user_file.side_effect = FileNotFoundError("token.json not found")

        # Expect a FileNotFoundError to be raised
        with self.assertRaisesRegex(FileNotFoundError, "token.json not found"):
            upload_short.main()

        # Verify that credentials loading was attempted
        mock_credentials.from_authorized_user_file.assert_called_once_with(upload_short.TOKEN_FILE)
        # Verify no print statements occurred before this critical error
        mock_print.assert_not_called()


        mock_print.assert_any_call("Uploading Short...")
        # Get all actual print calls that were made
        all_printed_messages = [call_args.args[0] for call_args in mock_print.call_args_list if call_args.args]
        # Verify that "Uploading Short..." was printed and no other messages occurred
        mock_print.assert_called_once_with("Uploading Short...")
        
        # Verify next_chunk was called at least once before the error
        mock_insert_request.next_chunk.assert_called_once()

        # Verify that no progress, success, or video ID messages were printed after the error
        self.assertFalse(any("Uploaded" in msg and msg != "Uploading Short..." for msg in all_printed_messages),
                         "Did not expect any 'Uploaded' progress messages after error.")
        self.assertFalse(any("Upload successful!" in msg for msg in all_printed_messages),
                         "Did not expect 'Upload successful!' after error.")
        self.assertFalse(any("Video ID:" in msg for msg in all_printed_messages),
                         "Did not expect 'Video ID' after error.")
        self.assertFalse(any("Watch it here:" in msg for msg in all_printed_messages),
                         "Did not expect 'Watch it here' message after error.")
        
        mock_insert_request.next_chunk.assert_called_once()
    @patch('upload_short.Credentials')
    @patch('upload_short.build') # Need to patch build even if not called, as it's a global dependency
    @patch('upload_short.MediaFileUpload')
    @patch('builtins.print')
    def test_video_file_not_found(self, mock_print, mock_media_file_upload, mock_build, mock_credentials):
        """
        Tests error handling when the VIDEO_FILE is not found.
        """
        # Setup mocks for successful credential loading
        mock_credentials.from_authorized_user_file.return_value = MagicMock()

        # Simulate FileNotFoundError when MediaFileUpload tries to open the video file
        mock_media_file_upload.side_effect = FileNotFoundError("short.mp4 not found")

        # Expect a FileNotFoundError to be raised
        with self.assertRaisesRegex(FileNotFoundError, "short.mp4 not found"):
            upload_short.main()

        # Verify credentials were loaded successfully
        mock_credentials.from_authorized_user_file.assert_called_once_with(upload_short.TOKEN_FILE)
        # Verify MediaFileUpload was attempted with correct arguments
        mock_media_file_upload.assert_called_once_with(
            upload_short.VIDEO_FILE,
            chunksize=-1,
            resumable=True
        )
        
        # Verify "Uploading Short..." was printed as it occurs before MediaFileUpload is called
        mock_print.assert_called_once_with("Uploading Short...")
        # Verify no other progress or success messages were printed
        for call_args in mock_print.call_args_list[1:]: # Check calls after the first 'Uploading Short...'
            if call_args.args and ("Uploaded" in call_args.args[0] or "Upload successful!" in call_args.args[0]):
                self.fail(f"Unexpected print call: {call_args.args[0]}")
        mock_print.assert_called_once_with("Uploading Short...")
        # Since 'assert_called_once_with' ensures only one specific call,
        # checking the total call count confirms no other messages were printed.
        self.assertEqual(mock_print.call_count, 1,
                         f"Expected exactly one print call, but got {mock_print.call_count}.")
        
        # Verify "Uploading Short..." was printed as it occurs before MediaFileUpload is called
        mock_print.assert_called_once_with("Uploading Short...")
        # Verify that no other print statements occurred
        self.assertEqual(mock_print.call_count, 1,
                         f"Expected exactly one print call, but got {mock_print.call_count}.")