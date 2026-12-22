import importlib.util
import pathlib
import tempfile
import unittest
import zipfile

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / 'scripts/fabric_inventory_excel.py'
spec = importlib.util.spec_from_file_location('excel', SCRIPT)
excel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(excel)


class InventoryTest(unittest.TestCase):
    def test_roundtrip_and_mapping(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / 'input.xlsx'
            row = [201, 101, 'CC-001', '001', '示例面料', '01', 20, 0]
            excel.write(path, [excel.HEADERS, row, [''] * 8])
            result = excel.parse(path)
            self.assertEqual(result['row_mapping'], [2])
            self.assertEqual(result['items'], [{'color_card_id': 101, 'reserve_for_nsy': 0}])

    def test_invalid_stock_and_card_id(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / 'invalid.xlsx'
            excel.write(path, [excel.HEADERS, [201, '', 'CC-001', '001', '', '01', 20, ''], [201, 102, 'CC-002', '002', '', '02', 20, '']])
            result = excel.parse(path)
            self.assertEqual(len(result['errors']), 2)
            self.assertIn('色卡ID', result['errors'][0]['message'])
            self.assertIn('库存', result['errors'][1]['message'])

    def test_formula_and_nonrow_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / 'formula.xlsx'
            excel.write(path, [excel.HEADERS, [201, 101, 'CC-001', '001', '', '01', 20, 1]])
            with zipfile.ZipFile(path) as archive:
                parts = {name: archive.read(name) for name in archive.namelist()}
            parts['xl/worksheets/sheet1.xml'] = parts['xl/worksheets/sheet1.xml'].replace(
                b'<c r="H2" t="inlineStr"><is><t xml:space="preserve">1</t></is></c>',
                b'<c r="H2"><f>1+1</f><v>2</v></c>',
            )
            with zipfile.ZipFile(path, 'w') as archive:
                for name, value in parts.items():
                    archive.writestr(name, value)
            result = excel.parse(path)
            self.assertIn('公式', result['errors'][0]['message'])

    def test_limits_and_formats(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                excel.read(pathlib.Path(directory) / 'input.xls')
            path = pathlib.Path(directory) / 'large.xlsx'
            excel.write(path, [excel.HEADERS] + [[201, 101, 'CC-001', '001', '', '01', 20, 0]] * 501)
            with self.assertRaises(ValueError):
                excel.parse(path)

    def test_error_file_preserves_query_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / 'input.xlsx'
            excel.write(path, [excel.HEADERS, [201, 101, 'CC-001', '001', '', '01', 20, 0]])
            envelope = excel.parse(path)
            output = pathlib.Path(directory) / 'errors.xlsx'
            excel.errors(envelope, {'errors': [{'row_index': 1, 'message': 'bad'}]}, output)
            self.assertEqual(excel.read(output)[1][8], 'bad')


if __name__ == '__main__':
    unittest.main()
