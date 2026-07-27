import os
import logging
# Lazy imports inside methods

logger = logging.getLogger(__name__)

class GCSClient:
    def __init__(self, bucket_name):
        from google.cloud import storage
        self.bucket_name = bucket_name
        self.client = storage.Client()
        self.bucket = self.client.bucket(bucket_name)

    def upload_file(self, local_path, remote_path):
        """Uploads a file to the bucket."""
        try:
            blob = self.bucket.blob(remote_path)
            blob.upload_from_filename(local_path)
            logger.info(f"Uploaded {local_path} to {remote_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to upload {local_path} to {remote_path}: {e}")
            return False

    def download_file(self, remote_path, local_path):
        """Downloads a file from the bucket."""
        try:
            os.makedirs(os.path.dirname(local_path), exist_ok=True)
            blob = self.bucket.blob(remote_path)
            blob.download_to_filename(local_path)
            logger.info(f"Downloaded {remote_path} to {local_path}")
            return True
        except Exception as e:
            # Check for NotFound using string comparison if exception import is too slow
            if "404" in str(e) or "Not Found" in str(e):
                logger.warning(f"File {remote_path} not found in GCS.")
                return False
            logger.error(f"Failed to download {remote_path} to {local_path}: {e}")
            return False

    def list_files(self, prefix, delimiter=None):
        """Lists files in the bucket with a given prefix, optionally using a delimiter."""
        try:
            blobs = self.client.list_blobs(self.bucket_name, prefix=prefix, delimiter=delimiter)
            # If delimiter is used, blobs will only contain items directly under prefix, 
            # and blobs.prefixes will contain the "subfolders".
            file_names = [blob.name for blob in blobs]
            if delimiter:
                return {"files": file_names, "prefixes": list(blobs.prefixes)}
            return file_names
        except Exception as e:
            logger.error(f"Failed to list files with prefix {prefix}: {e}")
            return [] if not delimiter else {"files": [], "prefixes": []}

    def delete_file(self, remote_path):
        """Deletes a file from the bucket."""
        try:
            blob = self.bucket.blob(remote_path)
            blob.delete()
            logger.info(f"Deleted {remote_path} from GCS")
            return True
        except Exception as e:
            if "404" in str(e) or "Not Found" in str(e):
                return False
            logger.error(f"Failed to delete {remote_path}: {e}")
            return False

    def delete_folder(self, folder_path):
        """Deletes all blobs with a given prefix (simulating folder deletion)."""
        try:
            blobs = self.client.list_blobs(self.bucket_name, prefix=folder_path)
            for blob in blobs:
                blob.delete()
            logger.info(f"Deleted folder {folder_path} from GCS")
            return True
        except Exception as e:
            logger.error(f"Failed to delete folder {folder_path}: {e}")
            return False
