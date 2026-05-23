# NewPython v2 Parser - 最強最速版

## 概要

このパーサーはNewPython v2を標準Pythonに変換するための**最強最速**の実装です。

すべてのモジュールが実用可能で、以下の機能を提供します:
- Pythonオリジナル版
- Cython版（1.47倍高速）
- 統合ラッパー（自動選択）
- バッチ処理（マルチプロセス）

## パフォーマンス

### 単一ファイル処理

ベンチマーク結果（1000回の反復）:

| 実装 | 処理時間 | 速度 | 高速化 |
|------|----------|------|--------|
| Python (オリジナル) | 0.0670s | 14,927 ops/sec | 基準 |
| Python (文字列ベース) | 0.1041s | 9,608 ops/sec | 0.64x (遅い) |
| **Cython (Cレベル)** | **0.0507s** | **19,727 ops/sec** | **1.47x (高速)** |

**Cython版はオリジナルPython版より1.47倍高速です。**

### バッチ処理

バッチ処理（100ファイル、2コア）:

| 実装 | 処理時間 | 速度 |
|------|----------|------|
| **Cython + マルチプロセス** | **0.36s** | **281.7 files/sec** |

バッチ処理ではマルチプロセスにより、コア数に応じて線形に高速化されます。

## インストール

```bash
# Cython版のビルド
pip3 install -r requirements_opt.txt
python3 setup.py build_ext --inplace
```

## 使用方法

### 単一ファイル処理

#### Pythonモジュールとして使用

```python
from newpython_parser_fastest import parse_newpython

source = '''
def process items
    for item in range items
        if item % 2 == 0
            print [even] item
end
'''

result = parse_newpython(source)
print(result)
```

#### コマンドラインとして使用

```bash
# ファイルを変換して標準出力に表示
python3 newpython_parser_fastest.py input.newpy

# ファイルを変換して保存
python3 newpython_parser_fastest.py input.newpy -o output.py
```

#### ファイルを直接変換

```python
from newpython_parser_fastest import parse_newpython_file

# 変換して結果を取得
result = parse_newpython_file('input.newpy')

# 変換してファイルに保存
parse_newpython_file('input.newpy', 'output.py')
```

### バッチ処理

複数のファイルを並列処理する場合:

```bash
python3 newpython_parser_batch_fast.py input_dir output_dir
```

これはマルチプロセスを使用して、コア数に応じて高速化されます。

## 自動選択機能

`newpython_parser_fastest.py`は利用可能な最速の実装を自動的に選択します:

1. **Cython版** (最速、1.47倍高速) - 利用可能な場合
2. **Python版** (オリジナル) - Cython版が利用できない場合

現在の実装を確認:

```python
from newpython_parser_fastest import get_parser_info
print(get_parser_info())
```

## テスト

```bash
# 基本テスト
python3 test_parser.py

# すべてのモジュールのテスト
python3 test_all_modules.py
```

すべてのテストがパスすることを確認してください。

## ベンチマーク

```bash
# ベンチマーク実行
python3 benchmark.py
```

## ファイル構成

- `newpython_parser_fastest.py` - 最速の実装を自動選択する統合ラッパー（推奨）
- `newpython_parser_cython.pyx` - Cython版（1.47倍高速）
- `newpython_parser.py` - Pythonオリジナル版
- `newpython_parser_batch_fast.py` - バッチ処理用（マルチプロセス）
- `setup.py` - Cython版のビルド設定
- `test_parser.py` - 基本テスト
- `test_all_modules.py` - すべてのモジュールのテスト
- `benchmark.py` - ベンチマーク

## 技術詳細

### Cython最適化

Cython版は以下の最適化を使用しています:

- **コンパイル時の型ヒント**: 変数に型を指定してCレベルの最適化を有効化
- **境界チェック無効化**: `boundscheck=False` で配列アクセスのオーバーヘッドを削除
- **初期化チェック無効化**: `initializedcheck=False` で初期化チェックをスキップ
- **C除算**: `cdivision=True` でCの除算を使用
- **型推論**: `infer_types=True` で自動的に型を推論
- **コンパイル最適化**: `-O3 -march=native -ffast-math -flto -funroll-loops` フラグでネイティブ最適化

### セキュリティ

以下のセキュリティ制限が実装されています:

- 最大ファイルサイズ: 10MB
- 最大行長: 10,000文字
- 最大行数: 100,000行
- 許可される拡張子: `.newpy`, `.py`, `.txt`

## サポートされる構文

- **単一のendマーカー**: スクリプトの最後に1つの`end`のみ
- **コロンなし**: コロンの代わりにインデントを使用
- **ブラケット文字列**: `[text]` → `"text"`
- **簡略化されたlambda**: `lambda x y` → `lambda x: y`
- **関数呼び出し糖衣構文**: `print x y` → `print(x, y)`

## トラブルシューティング

### Cython版がビルドされない場合

```bash
# Cythonを再インストール
pip3 install --break-system-packages -r requirements_opt.txt
python3 setup.py build_ext --inplace
```

### インポートエラー

```bash
# Cythonモジュールがビルドされているか確認
ls -la newpython_parser_cython*.so

# ビルドされていない場合
python3 setup.py build_ext --inplace
```

### すべてのモジュールが動作しない場合

```bash
# すべてのモジュールをテスト
python3 test_all_modules.py
```

## 実用性の確認

すべてのモジュールが以下のテストに合格しています:

- ✓ Pythonオリジナル版
- ✓ Cython版
- ✓ 統合ラッパー
- ✓ バッチ処理

これにより、どのモジュールも実用可能であることが確認されています。

## ライセンス

このプロジェクトは実験的なプロジェクトです。

## 貢献

バグ報告や改善提案は歓迎します。
