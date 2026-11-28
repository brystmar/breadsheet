import logging
from os import path

from flask_restful import Resource
from markdown import markdown

logger = logging.getLogger(__name__)


class ReadmeApi(Resource):
    """Endpoint: /api/v1/readme"""

    def get(self) -> dict:
        """Returns the README file for this project, formatted in html."""

        try:
            # Open the README file
            with open(path.curdir + '/README.md', 'r') as markdown_readme:
                # Read the file
                content = markdown_readme.read()

                # Convert to HTML
                output = markdown(content)
                return {'message': 'Success', 'data': output}, 200

        except FileNotFoundError:
            error_msg = "File not found."
            logger.exception(error_msg)
            return {'message': 'Error', 'data': error_msg}, 404

        except ValueError:
            error_msg = "Error attempting to compile the README file.)"
            logger.exception(error_msg)
            return {'message': 'Error', 'data': error_msg}, 500
