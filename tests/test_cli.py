import contextlib
import hashlib
import io
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

from cas_rn_check import cli

USAGE = 'usage: cas-rn-check <file>\n'
HELP = USAGE + 'Check one saved CAS Registry Number.\n'
ERROR_HASHES = {
    'unreadable': '6c7671a3105004067f7fedbae1e8e249',
    'too-large': 'cfae5a5ed3d6f1cd8f9b0cff613875c8',
    'bad-char': '28cb02d3cdfee6fee6925c2200b23312',
    'bad-shape': 'fb7bfac2c2d6f0b8e599a8956b73f32c',
    'bad-length': '2cb2171f55a9298af15610676dccb6bf',
    'bad-check': 'de7b50bd37fe82697068743acd95f631',
}


def invoke(args, data=None, open_error=None, read_error=None):
    stdout, stderr = io.StringIO(), io.StringIO()
    with patch.object(sys, 'argv', ['cas-rn-check'] + args), \
         contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr), \
         patch.object(cli.os, 'open', side_effect=open_error, return_value=42) as opened, \
         patch.object(cli.os, 'read', side_effect=read_error, return_value=data) as read, \
         patch.object(cli.os, 'close') as closed:
        status = cli.main()
    return status, stdout.getvalue(), stderr.getvalue(), opened, read, closed


def module(*args, env=None):
    return subprocess.run([sys.executable, '-B', *args], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, env=env, check=False)


class TestCLI(unittest.TestCase):
    def assert_error(self, result, code):
        status, out, err = result[:3]
        self.assertEqual((status, out, err), (1, 'error ' + code + '\n', ''))
        self.assertEqual(hashlib.md5(out.encode()).hexdigest(), ERROR_HASHES[code])

    def assert_pass(self, data, token, digest=None):
        result = invoke(['file'], data)
        self.assertEqual(result[:3], (0, 'cas-rn ' + token + '\n', ''))
        result[3].assert_called_once_with('file', os.O_RDONLY)
        result[4].assert_called_once_with(42, 65)
        result[5].assert_called_once_with(42)
        if digest:
            self.assertEqual(hashlib.md5(result[1].encode()).hexdigest(), digest)

    def test_filename_dash_opened(self):
        result = invoke(['-'], b'107-07-3\n')
        self.assertEqual(result[:3], (0, 'cas-rn 107-07-3\n', ''))
        result[3].assert_called_once_with('-', os.O_RDONLY)

    def test_empty_path_unreadable(self):
        self.assert_error(invoke([''], open_error=FileNotFoundError()), 'unreadable')

    def test_missing_path_unreadable(self):
        result = module('-m', 'cas_rn_check', 'missing-file')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (1, b'error unreadable\n', b''))

    def test_directory_unreadable(self):
        result = module('-m', 'cas_rn_check', 'samples')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (1, b'error unreadable\n', b''))

    def test_permission_unreadable(self):
        self.assert_error(invoke(['file'], open_error=PermissionError()), 'unreadable')

    def test_read_oserror_unreadable(self):
        result = invoke(['file'], read_error=OSError())
        self.assert_error(result, 'unreadable')
        result[5].assert_called_once_with(42)

    def test_read_isadir_unreadable(self):
        result = invoke(['file'], read_error=IsADirectoryError(21, 'directory'))
        self.assert_error(result, 'unreadable')
        result[5].assert_called_once_with(42)

    def test_single_read_65(self):
        result = invoke(['file'], b'A' * 65)
        self.assert_error(result, 'too-large')
        result[4].assert_called_once_with(42, 65)
        result[5].assert_called_once_with(42)

    def test_help_columns_20(self):
        self.check_columns('20')

    def test_help_columns_80(self):
        self.check_columns('80')

    def check_columns(self, columns):
        env = {'COLUMNS': columns}
        result = module('-m', 'cas_rn_check', '--help', env=env)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, HELP.encode(), b''))

    def test_module_clean(self):
        result = module('-m', 'cas_rn_check', 'samples/clean.txt')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b'cas-rn 107-07-3\n', b''))

    def test_cli_module_clean(self):
        result = module('-m', 'cas_rn_check.cli', 'samples/clean.txt')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b'cas-rn 107-07-3\n', b''))

    def test_import_does_not_run(self):
        result = module('-c', 'import cas_rn_check.cli')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b'', b''))

    def test_failing_sample(self):
        with open('samples/failing.txt', 'rb') as source:
            self.assertEqual(source.read(), b'107-07-4\n')
        result = module('-m', 'cas_rn_check', 'samples/failing.txt')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (1, b'error bad-check\n', b''))
        self.assertEqual(hashlib.md5(result.stdout).hexdigest(), ERROR_HASHES['bad-check'])

    def test_clean_sample_bytes(self):
        with open('samples/clean.txt', 'rb') as source:
            self.assertEqual(source.read(), b'107-07-3\n')

    def test_no_substance_word(self):
        output = invoke(['file'], b'107-07-3')[1]
        self.assertTrue(all(not c.isalpha() or c in 'casrn' for c in output))

    def test_bad_check_hides_input(self):
        result = invoke(['file'], b'107-07-4')
        self.assert_error(result, 'bad-check')
        self.assertNotIn('107-07-4', result[1])


usage_cases = {
    'zero_args_usage': [], 'two_args_usage': ['first', 'second'],
    'help_plus_path_is_usage': ['--help', 'file'], 'h_plus_path_is_usage': ['-h', 'file'],
    'unknown_flag_usage': ['--version'], 'double_dash_usage': ['--'],
    'dash_help_word_usage': ['-help'], 'newline_in_flag_one_line': ['-flag\nsecret'],
}
for name, args in usage_cases.items():
    def test(self, args=args):
        result = invoke(args)
        self.assertEqual(result[:3], (2, '', USAGE))
        result[3].assert_not_called()
    setattr(TestCLI, 'test_' + name, test)

for name, arg in [('help_h_exact', '-h'), ('help_long_exact', '--help')]:
    def test(self, arg=arg):
        result = invoke([arg])
        self.assertEqual(result[:3], (0, HELP, ''))
        result[3].assert_not_called()
    setattr(TestCLI, 'test_' + name, test)

error_cases = {
    '64_a_bad_char': (b'A'*64, 'bad-char'),
    '65_a_too_large': (b'A'*65, 'too-large'),
    'valid_prefix_65_too_large': (b'107-07-3' + b'A'*57, 'too-large'),
    '63_a_lf_bad_char': (b'A'*63 + b'\n', 'bad-char'),
    '64_a_lf_too_large': (b'A'*64 + b'\n', 'too-large'),
    'space_bad_char': (b'107 07 3', 'bad-char'), 'letter_bad_char': (b'107-0A-3', 'bad-char'),
    'short_group_with_letter_bad_char': (b'1-0A-3', 'bad-char'),
    'long_group_with_letter_bad_char': (b'12345678-0A-0', 'bad-char'),
    'x_check_digit_bad_char': (b'107-07-X', 'bad-char'),
    'tab_bad_char': (b'107-07-3\t', 'bad-char'), 'cr_bad_char': (b'107-07-3\r', 'bad-char'),
    'crlf_bad_char': (b'107-07-3\r\n', 'bad-char'),
    'second_lf_bad_char': (b'107-07-3\n\n', 'bad-char'),
    'second_record_bad_char': (b'107-07-3\n107-07-4', 'bad-char'),
    'nul_bad_char': (b'107-07-3' + bytes([0]), 'bad-char'),
    'unicode_digit_bad_char': ('１07-07-3'.encode(), 'bad-char'),
    'en_dash_bad_char': ('107–07-3'.encode(), 'bad-char'),
    'plus_bad_char': (b'107-07+3', 'bad-char'), 'trailing_space_bad_char': (b'107-07-3 ', 'bad-char'),
    'empty_bad_shape': (b'', 'bad-shape'), 'lone_lf_bad_shape': (b'\n', 'bad-shape'),
    'digits_only_bad_shape': (b'107073', 'bad-shape'), 'one_hyphen_bad_shape': (b'107-073', 'bad-shape'),
    'extra_group_bad_shape': (b'107-07-3-0', 'bad-shape'), 'three_hyphens_bad_shape': (b'---', 'bad-shape'),
    '64_hyphens_bad_shape': (b'-'*64, 'bad-shape'), '64_digits_bad_shape': (b'1'*64, 'bad-shape'),
    'two_hyphens_only_bad_length': (b'--', 'bad-length'), 'first_one_bad_length': (b'1-00-0', 'bad-length'),
    'first_eight_bad_length': (b'12345678-00-0', 'bad-length'), 'second_one_bad_length': (b'10-0-0', 'bad-length'),
    'second_three_bad_length': (b'10-000-0', 'bad-length'), 'check_two_bad_length': (b'10-00-00', 'bad-length'),
    'check_empty_bad_length': (b'10-00-', 'bad-length'), 'first_empty_bad_length': (b'-00-0', 'bad-length'),
    'second_empty_bad_length': (b'10--0', 'bad-length'),
    'published_wrong_digit': (b'107-07-4', 'bad-check'), 'complement_fails': (b'107-07-7', 'bad-check'),
    'quotient_digit_fails': (b'12-00-1', 'bad-check'), 'six_digit_wrong': (b'1234-56-5', 'bad-check'),
    'seven_digit_wrong': (b'1000000-00-0', 'bad-check'), 'leading_zero_wrong': (b'0107-07-4', 'bad-check'),
}
for name, (data, code) in error_cases.items():
    def test(self, data=data, code=code):
        self.assert_error(invoke(['file'], data), code)
    setattr(TestCLI, 'test_' + name, test)

pass_cases = {
    'published_pass': (b'107-07-3\n', '107-07-3', '4fa90b105e234cc8d9e3a986c5542d84'),
    'published_without_lf': (b'107-07-3', '107-07-3', '4fa90b105e234cc8d9e3a986c5542d84'),
    'sum_10_passes': (b'12-00-0', '12-00-0', '53963b0ad40cebb55ad6a1a726225cec'),
    'remainder_0_passes': (b'50-00-0', '50-00-0', '8287f6b4233f38c68591fc29eedf4b6b'),
    'all_zero_passes': (b'00-00-0', '00-00-0', '756999acaaa021adf13a2bd9c90e74e5'),
    'remainder_9_passes': (b'00-59-9', '00-59-9', '077a74dd31b391261b1d94e565f279cd'),
    'six_digit_passes': (b'1234-56-6', '1234-56-6', '300414159c20429f2970aebb2d37a01c'),
    'seven_digit_passes': (b'1000000-00-9', '1000000-00-9', '25b2845db129bb48fd1c7a9b1e2eed30'),
    'nines_pass': (b'9999999-99-5', '9999999-99-5', 'c3b7d3903226dd1002b0371c6c060eff'),
    'leading_zero_kept': (b'0107-07-3', '0107-07-3', '8ad89225108f4cb783c276fa34161c86'),
}
for name, (data, token, digest) in pass_cases.items():
    def test(self, data=data, token=token, digest=digest):
        self.assert_pass(data, token, digest)
    setattr(TestCLI, 'test_' + name, test)
