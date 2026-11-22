import unittest
from unittest import mock

import pinecone

from pathlib import Path

from cci.pinecone_accessor import _ASSISTANT_NAME, _batch_upload_files, _check_file_exists, _list_files


def _client(describe_file: mock.Mock) -> mock.Mock:
    """
    A stand-in for pinecone.Pinecone whose assistants.describe_file is `describe_file`.
    """
    pc = mock.Mock(spec=pinecone.Pinecone)
    pc.assistants.describe_file = describe_file
    return pc


class TestCheckFileExists(unittest.TestCase):

    def test_true_when_the_assistant_has_the_file(self) -> None:
        describe_file = mock.Mock(return_value=mock.Mock(status="Available"))

        self.assertTrue(_check_file_exists(_client(describe_file), "521584-en"))
        describe_file.assert_called_once_with(assistant_name=_ASSISTANT_NAME, file_id="521584-en")

    def test_false_when_the_file_is_not_found(self) -> None:
        describe_file = mock.Mock(side_effect=pinecone.NotFoundError())

        self.assertFalse(_check_file_exists(_client(describe_file), "521584-en"))

    def test_uses_the_given_assistant(self) -> None:
        describe_file = mock.Mock(return_value=mock.Mock(status="Processing"))

        self.assertTrue(_check_file_exists(_client(describe_file), "521584-fr", "other"))
        describe_file.assert_called_once_with(assistant_name="other", file_id="521584-fr")

    def test_other_errors_are_not_hidden(self) -> None:
        describe_file = mock.Mock(side_effect=pinecone.UnauthorizedError())

        with self.assertRaises(pinecone.UnauthorizedError):
            _check_file_exists(_client(describe_file), "521584-en")


class TestListFiles(unittest.TestCase):

    def test_returns_every_file_of_the_assistant(self) -> None:
        files = [mock.Mock(id="521584-en"), mock.Mock(id="521584-fr")]
        pc = mock.Mock(spec=pinecone.Pinecone)
        pc.assistants.list_files.return_value.to_list.return_value = files

        self.assertEqual(_list_files(pc), files)
        pc.assistants.list_files.assert_called_once_with(assistant_name=_ASSISTANT_NAME)

    def test_uses_the_given_assistant(self) -> None:
        pc = mock.Mock(spec=pinecone.Pinecone)
        pc.assistants.list_files.return_value.to_list.return_value = []

        self.assertEqual(_list_files(pc, "other"), [])
        pc.assistants.list_files.assert_called_once_with(assistant_name="other")

