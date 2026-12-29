# ComfyUI PromptPalette-F

## ノード一覧

| ノード | 説明 |
|---|---|
| [PromptPalette-F](#promptpalette-f) | チェックボックスでフレーズをON/OFF、重み調整、グループ一括制御ができるプロンプトエディタ |
| [Simple Multi Concat Text](#simple-multi-concat-text) | 最大5つのテキスト入力を区切り文字で結合 |
| [Simple Key Value JSON](#simple-key-value-json) | キーと値のテキストのペアからシンプルな JSON を作る（LLM にラベル付きテキストを渡す用） |
| [Simple Cast Numbers to String](#simple-cast-numbers-to-string) | 最大4つの数値を区切り文字で結合して文字列にする（`1024x768`・`16:9` など） |
| [Get First Word](#get-first-word) | 区切り語（文字列または正規表現）より前の部分を取り出す |
| [Get First Word (List)](#get-first-word-list) | Get First Word をリストの各要素に適用 |
| [Prompt Tabs](#prompt-tabs) | 名前付きタブで複数のプロンプトを保持し、アクティブなタブの内容を出力 |
| [Prompt Tabs + Translate](#prompt-tabs--translate) | Prompt Tabs に原文/訳文ペアと即時翻訳ボタン（googletrans）を追加 |
| [Gemma Translate](#gemma-translate実験的ノード) | CLIPLoader で読み込んだ Gemma4 / Qwen3-VL でワークフロー実行時に翻訳 |
| [Gemma Image Prompt](#gemma-image-prompt実験的ノード) | 画像や動画を Gemma4 / Qwen3-VL で解析し、画像生成用プロンプトを作成 |
| [PlamoTranslate-F](#plamotranslate-f) | PLaMo3 翻訳モデルをローカル実行。入力中のリアルタイム翻訳にも対応 |
| [Node Value Template](#node-value-template) | 他ノードのプロパティ値をテンプレート出力 |
| [Metadata Viewer-F](#metadata-viewer-f) | 画像・動画をドロップするだけで、グラフを実行せずに埋め込みメタデータ（プロンプト・ワークフロー等）を表示。`image` 入力をつなげば実行結果のメタデータも確認可能 |

[English](#comfyui-promptpalette-f-1)

## (共通)インストール

1. ComfyUIの `custom_nodes` ディレクトリにクローン

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/id-fa/ComfyUI-PromptPalette-F prompt-palette-f
cd prompt-palette-f
pip install -r requirements.txt
```

2. ComfyUIを再起動

もしくはComfyUI Managerからインストール（※少し古いバージョンになることがあります）

---

# PromptPalette-F

トリガーワードやフレーズのメモを取りつつトグルでオン・オフを切り替えできるComfyUI用カスタムノード

![Screenshot](examples/promptpalette_screenshot.png)

![Example](examples/promptpalette_screenshot2.png)

## 機能

- **フレーズの切り替え** - チェックボックスでのON/OFF切り替え
- **フレーズの重み調整** - +/-ボタンでの重み調整 （※最初の単語のみ）
- **グループ一括制御** - `[グループ名]` タグでフレーズをグループ化して一括制御
- **カスタム区切り文字** - 結合するための区切り文字設定（デフォルト：カンマ+スペース）
- **出力** - カスタム区切り文字で連結されたテキスト

## 使い方

1. **ノードを追加**: `PromptPalette-F` ノードをワークフローに追加
2. **テキスト編集**:
   - **Edit**ボタンをクリックして編集モードに切り替え
   - 1行に1つのフレーズを入力
   - **Save**ボタンをクリックして編集を完了
3. **フレーズ制御**:
   - 表示モードで**チェックボックス**を切り替えてフレーズを有効/無効化
   - **+/-ボタン**でフレーズの重みを調整
   - **グループボタン**でグループ全体を一括制御
4. **カスタム区切り文字の設定**（オプション）:
   - separatorフィールドでフレーズを結合する区切り文字を設定（デフォルト：`, `）
   - 区切り文字なし/間隔なしの場合は空文字列を使用
5. **説明コメントの追加**（オプション）:
   - `#` で始まる行を追加して説明コメントを記述
   - コメントは次のフレーズの上に説明テキストとして表示
6. **出力**:
   - 選択されたフレーズが設定された区切り文字で出力される

## 高度な使い方

### コメントの種類

- **切り替えコメント（`//`）**: `//` で始まる行はチェックボックスがOFFの状態がデフォルトになる
- **説明コメント（`#`）**: `#` で始まる行は次のフレーズの上に説明テキストとして表示

### グループ機能

- **基本的な使い方**: 行の末尾に `[グループ名]` を追加してグループを作成
- **複数グループ**: 1つのフレーズに複数のグループタグを設定可能（例：`[nature][style1]`）
- **グループ制御**: ノード上部に表示されるグループボタンで一括制御
- **エスケープ**: 実際の角括弧を出力したい場合は `\[` と `\]` でエスケープ

#### グループ使用例:
```
beautiful landscape [nature-warm1]
sunset colors [nature-warm2]
// character design [char1]
anime girl [char1][char2]
high quality
model \[v2.1\] settings [model21]
```

### 設定項目

Nodes 2.0モードでは編集モード時の設定行に省略表示されます。括弧内が省略名。

- **text** - メインの入力テキスト（1行に1フレーズ）
- **prefix** - テキストの前に置く文字列（複数ノード連結用）
- **separator** （`Sep`） - フレーズを結合する際の区切り文字（デフォルト：`, `）
- **trailing_separator** （`Trail`） - 最後のフレーズの後にも区切り文字を追加
- **separator_newline** （`Sep NL`） - 各区切り文字の後に改行を追加
- **add_newline** （`End NL`） - 最終出力の末尾に改行を追加
- **prefix_separator** （`Prefix Sep`） - prefix と本文の間に separator を挿入する（デフォルトOFF。OFFなら `prefix + 本文` がそのまま連結される）
- **empty_when_no_selection** （`Empty if no sel`） - 選択されているフレーズが1つもない時に、出力(text / selected_text / selected_list)をすべて Python `None` にする。prefix も改行も出力されない。下流で [rgthree Any Switch](https://github.com/rgthree/rgthree-comfy) などの `value is None` を判定するスイッチに繋いで、選択ゼロ時に別の入力へルーティングする用途を想定（デフォルトOFF）

---

# Simple Multi Concat Text

- カテゴリ: `PromptPalette-F`
- 表示名: `Simple Multi Concat Text`
- クラス: `SimpleMultiConcatText`

最大5つのテキスト入力を区切り文字で連結するUIなしのユーティリティノードです。

![screenshot](examples/simplemulticoncat_screenshot.png)

入力:

| 入力 | 型 | 説明 |
| --- | --- | --- |
| `text1`〜`text5` | STRING | 連結するテキスト（すべて接続専用のスロット。未接続・空・None の入力は自動的に除外されるので `a,,b` のような区切り文字の連続が発生しません） |
| `separator` | STRING | 連結時の区切り文字（デフォルト：`""`＝空文字）。`\n`（改行）・`\t`（タブ）・`\r`（復帰）と書くとその文字として解釈されます |
| `separator_newline` | BOOLEAN | ONで区切り文字の後に改行を追加。`separator=""` のときでも機能し、その場合は改行のみで行ごとに連結されます（デフォルトOFF） |
| `add_newline` | BOOLEAN | ONで出力末尾に改行を追加。有効な入力が1つもないときはスキップされます（デフォルトOFF） |
| `unescape_inputs` | BOOLEAN | ONで `text1`〜`text5` の中の `\n`・`\t`・`\r` も改行・タブ・復帰として解釈します。Windowsのパスや正規表現など、バックスラッシュをそのまま使うテキストではOFFのままにしてください（デフォルトOFF） |

出力:

| 出力 | 型 | 意味 |
| --- | --- | --- |
| `text` | STRING | 有効な入力を区切り文字で連結したテキスト |

---

# Simple Key Value JSON

- カテゴリ: `PromptPalette-F`
- 表示名: `Simple Key Value JSON`
- クラス: `SimpleKeyValueJson`

キーと値のテキストのペアから `{"key1": "value1", "key2": "value2"}` 形式のシンプルな JSON を作るUIなしのユーティリティノードです。ラベル付きのテキストを LLM に渡す用途を想定しています。値はテキストのみ、ネストはありません。

入力:

| 入力 | 型 | 説明 |
| --- | --- | --- |
| `key1`〜`key5` | STRING | 各ペアのキー（ラベル）。前後の空白は取り除かれます。キーが空のペアは出力に含まれません |
| `value1`〜`value5` | STRING | 各ペアの値（複数行可）。直接入力するか、他ノードの STRING をこのテキストフィールドに接続します。文字列以外が接続された場合は文字列化されます |
| `skip_empty_values` | BOOLEAN | ONで値が空（空白のみを含む）のペアを出力から除外（デフォルトOFF＝`"key": ""` として出力） |
| `pretty` | BOOLEAN | ONでインデント付きの複数行 JSON にする（デフォルトOFF＝1行） |

出力:

| 出力 | 型 | 意味 |
| --- | --- | --- |
| `json` | STRING | JSON 文字列。改行や `"` は JSON としてエスケープされ、日本語などはそのまま（`\uXXXX` にせず）出力されます。有効なペアが1つもないときは `{}` |

- 同じキーが複数ある場合は、最初に出てきた位置に、最後の値が入ります

---

# Simple Cast Numbers to String

- カテゴリ: `PromptPalette-F`
- 表示名: `Simple Cast Numbers to String`
- クラス: `SimpleCastNumbersToString`

最大4つの数値を区切り文字で結合して1つの文字列にするUIなしのユーティリティノードです。`1024` と `768` を `x` で結合して `1024x768`、`16` と `9` を `:` で結合して `16:9` のように使います。接続が1つだけでも動作し、その場合は数値を文字列に変換するだけになります。

入力:

| 入力 | 型 | 説明 |
| --- | --- | --- |
| `number1`〜`number4` | INT / FLOAT | 結合する数値（すべて接続専用のスロット。INT と FLOAT のどちらも接続できます）。未接続のスロットは飛ばされ、番号順に結合されます |
| `separator` | STRING | 数値の間に入れる文字（デフォルト：`,`）。`x` や `:` など任意の文字列を指定できます。`\n`（改行）・`\t`（タブ）・`\r`（復帰）と書くとその文字として解釈されます |
| `max_decimals` | INT | FLOAT を丸める小数点以下の最大桁数（0〜15、デフォルト：`6`）。末尾の `0` は取り除かれます（`1.50` → `1.5`、`2.0` → `2`）。INT の値は変更されません |

出力:

| 出力 | 型 | 意味 |
| --- | --- | --- |
| `text` | STRING | 数値を区切り文字で結合した文字列。1つも接続されていないときは空文字 |

---

# Get First Word

- カテゴリ: `PromptPalette-F`
- 表示名: `Get First Word`
- クラス: `GetFirstWord`

入力テキストから、指定した区切り文字（ストップワード）が最初に現れる位置より前の部分を取り出すUIなしのユーティリティノードです。先頭の単語の抽出や、プロンプトからのファイル名・フォルダ名生成などに使えます。

![screenshot](examples/getfirstnode_screenshot.png)

入力:

| 入力 | 型 | 説明 |
| --- | --- | --- |
| `text` | STRING | 入力テキスト（接続専用スロット） |
| `stop_word` | STRING | この文字列が最初に現れる位置より前を出力（デフォルト：`,`）。リテラルモードでは `\n` `\r` `\t` のエスケープシーケンスが展開されるので、1行ウィジェットで改行・タブを指定できます |
| `use_regex` | BOOLEAN | ONで `stop_word` を正規表現として解釈。無効なパターンの場合はテキスト全体を返します（例外を投げません）。ONのときはエスケープ展開はスキップ（デフォルトOFF） |
| `trim` | BOOLEAN | 結果の前後の空白・改行を除去（デフォルトON） |
| `remove_invalid_filename_chars` | BOOLEAN | Windowsのファイル名で禁止されている文字（`<>:"/\|?*` と制御文字）と末尾のドット・スペースを除去（デフォルトOFF） |
| `add_trailing_slash` | BOOLEAN | フォルダパスとして使えるよう末尾に `/` を追加。結果が空のときはスキップ（デフォルトOFF） |

`stop_word` が空文字の場合はテキスト全体を返します。

出力:

| 出力 | 型 | 意味 |
| --- | --- | --- |
| `text` | STRING | ストップワードより前の部分 |

---

## Get First Word (List)

- カテゴリ: `PromptPalette-F`
- 表示名: `Get First Word (List)`
- クラス: `GetFirstWordList`

`Get First Word` の処理を LIST 入力の各要素に適用するUIなしのユーティリティノードです。`PromptPalette-F` の `selected_list` 出力などと組み合わせて使えます。

入力:

| 入力 | 型 | 説明 |
| --- | --- | --- |
| `items` | LIST | 処理対象のリスト（接続専用スロット） |
| `stop_word` / `use_regex` / `trim` / `remove_invalid_filename_chars` / `add_trailing_slash` | — | `Get First Word` と同じ設定（各要素に適用） |
| `text_separator` | STRING | `text` 出力で結果を連結する際の区切り文字（デフォルト：`, `）。`list` 出力には影響しません |

出力:

| 出力 | 型 | 意味 |
| --- | --- | --- |
| `text` | STRING | 各要素の処理結果を `text_separator` で連結したテキスト |
| `list` | LIST | 各要素の処理結果のリスト（生の結果。区切り文字の影響を受けません） |

---

# Prompt Tabs

- カテゴリ: `PromptPalette-F`
- 表示名: `Prompt Tabs`
- クラス: `PromptTabs`

名前付きのプロンプトタブを好きなだけ1つのノードに保持できるメモ帳スタイルのテキストノードです。現在アクティブなタブのテキストを出力します。タブを切り替えることで、別のプロンプトを削除せずに残しておけるので、試行錯誤しながら以前のプロンプトに戻りたいときに便利です。

![screenshot](examples/prompt_tabs.png)

| 操作 | 方法 |
| --- | --- |
| タブ切り替え | タブをクリック |
| タブ追加 | `+` をクリック（タブ数は無制限。複数行に折り返して表示されます） |
| タブの改名 | タブをダブルクリック |
| タブ削除 | タブの `×` をクリック（確認ダイアログあり。最低1つのタブは必ず残ります） |

出力:

| 出力 | 型 | 意味 |
| --- | --- | --- |
| `text` | STRING | アクティブなタブの内容 |
| `label` | STRING | アクティブなタブの名前（`Tab 1`、`Tab 2`、または改名した名前） |

> 💡 アクティブなタブの名前は、非表示のウィジェット `label` としても保持されています。[Node Value Template](#node-value-template) から `%PromptTabs.label%` で参照できます（配線不要）。

---

# Prompt Tabs + Translate

- カテゴリ: `PromptPalette-F`
- 表示名: `Prompt Tabs + Translate`
- クラス: `PromptTabsTranslate`

`Prompt Tabs` の翻訳対応版です。各タブが **原文** と **翻訳文** の2つのフィールドを独立して保持し、どちらも自由に編集できます。`🇯🇵 日本語に翻訳` / `🇬🇧 英語に翻訳` / `🇨🇳 中国語に翻訳` の3ボタンで、原文をその言語へ翻訳して翻訳文フィールドに反映します。翻訳後の文章はそのまま手直しできます。

翻訳はボタンを押した時点でその場で実行されます（ワークフロー実行を待つ必要はありません）。翻訳には `googletrans` を利用するためAPIキーは不要です（`requirements.txt` に記載）。

![screenshot](examples/prompt_tabs_translate.png)

| 操作 | 方法 |
| --- | --- |
| タブ切り替え | タブをクリック |
| タブ追加 | `+` をクリック |
| タブの改名 | タブをダブルクリック |
| タブ削除 | タブの `×` をクリック（確認ダイアログあり。最低1つのタブは必ず残ります） |
| 翻訳 | 翻訳先の言語ボタンをクリック（原文を翻訳して翻訳文フィールドへ） |

出力:

| 出力 | 型 | 意味 |
| --- | --- | --- |
| `source` | STRING | アクティブなタブの原文 |
| `translated` | STRING | アクティブなタブの翻訳文 |
| `label` | STRING | アクティブなタブの名前 |

> 💡 アクティブなタブの名前は、非表示のウィジェット `label` としても保持されています。[Node Value Template](#node-value-template) から `%PromptTabsTranslate.label%` で参照できます（配線不要）。

---

# Gemma Translate（実験的ノード）

- カテゴリ: `PromptPalette-F`
- 表示名: `Gemma Translate`
- クラス: `GemmaTranslate`

> ⚠️ **実験的ノードです。** ComfyUIに最近追加されたGemma4テキストエンコーダの**テキスト生成（LLM）機能**を利用するため、**ComfyUI v0.21.0以降が必要**です。それより古いバージョンではノードは表示・登録されますが、実行すると翻訳できずエラー文字列を返します（他のノードには影響しません）。

`googletrans` を使う `Prompt Tabs + Translate` とは違い、こちらは**Gemma4のローカルLLMによる翻訳**を行います。`CLIPLoader` で読み込んだ Gemma4 モデルを `clip` 入力に接続し、ComfyUI標準の `TextGenerate` ノードと同じ生成処理（`clip.tokenize` → `clip.generate` → `clip.decode`）で翻訳します。外部サービスを使わずローカルで完結します。

![screenshot](examples/gemma_translate.webp)

モデルは `ComfyUI/models/text_encoders/` に配置します。

> ✅ **動作確認済みモデル**: `gemma4_e4b_it_fp8_scaled.safetensors`（現時点で動作確認が取れているモデルです）

> 🆕 **Qwen3-VL対応（ComfyUI v0.26.0以降）**: ComfyUI v0.26.0でQwenのVLモデルがサポートされたため、Gemma4の代わりに **Qwen3-VL** も同じ要領で使えます（`CLIPLoader` で読み込み、`clip` 入力に接続）。コードの変更は不要で、動作を確認済みです。Qwen3-VLを使う場合は **ComfyUI v0.26.0以降**が必要です。
>
> 🆕 **Qwen3.5 / 3.6 / 3.8 対応**: ComfyUI本体がQwen3.5系として読み込むモデル（Qwen3.5・3.6・3.8）も同じ要領で使えます。Qwen3.8 27B（ComfyUI v0.38.0）で動作を確認済みです。これらのモデルが持つMTP（投機的デコード）は、テキストのみの入力で出力が崩れたりComfyUIごと落ちたりすることがあるため、このノードでは使いません（`mtp=False`）。また、モデルが `<think>…</think>` の思考を出力した場合は自動で取り除きます。

> 📌 **実行のしかた**: このノードはモデルがワークフロー実行中にしか存在しないため、`Prompt Tabs + Translate` のような「ボタンで即時翻訳」はできません。**Queue Prompt（ワークフロー実行）時に翻訳が走り**、結果がノードの翻訳欄に表示されます。CLIP接続が必須なので単独実行はできません（翻訳専用ワークフローでの利用を想定）。

| 操作 | 方法 |
| --- | --- |
| 翻訳 | `target_language` を選んで **Queue Prompt**（実行後、翻訳欄に結果が反映されます） |
| 入れ替え | `⇅ 入れ替え` ボタンで元テキストと翻訳テキストを交換 |

入力:

| 入力 | 型 | 説明 |
| --- | --- | --- |
| `clip` | CLIP | `CLIPLoader` で読み込んだ Gemma4 エンコーダ（必須） |
| `text` | STRING | 翻訳する元テキスト |
| `target_language` | 選択 | 翻訳先の言語（`English` / `Japanese` / `Chinese`） |
| `max_length` | INT | 生成する最大トークン数（デフォルト：512） |
| `unload_after` | BOOLEAN | ONで翻訳後にモデルをVRAMからアンロード（`unload_all_models`）。翻訳専用ワークフロー向け。ComfyUIセッション全体のモデルキャッシュに影響します（デフォルトOFF） |

出力:

| 出力 | 型 | 意味 |
| --- | --- | --- |
| `source` | STRING | 入力した元テキスト |
| `translated` | STRING | 翻訳結果（コードフェンスや `Translation:` ラベル・引用符は除去されます） |

---

# Gemma Image Prompt（実験的ノード）

- カテゴリ: `PromptPalette-F`
- 表示名: `Gemma Image Prompt`
- クラス: `GemmaImagePrompt`

> ⚠️ **実験的ノードです。** `Gemma Translate` と同じく Gemma4 のテキスト生成機能を使うため **ComfyUI v0.21.0 以降が必要**です。さらに**画像認識（vision）対応の Gemma4 モデル**を使う必要があります。

> 🆕 **Qwen3-VL対応（ComfyUI v0.26.0以降）**: ComfyUI v0.26.0でQwenのVLモデルがサポートされたため、vision対応のGemma4の代わりに **Qwen3-VL**（画像認識対応）も同じ要領で使えます（`CLIPLoader` で読み込み、`clip` 入力に接続）。コードの変更は不要で、動作を確認済みです。Qwen3-VLを使う場合は **ComfyUI v0.26.0以降**が必要です。
>
> 🆕 **Qwen3.5 / 3.6 / 3.8 対応**: ComfyUI本体がQwen3.5系として読み込むモデル（Qwen3.5・3.6・3.8）も同じ要領で使えます。Qwen3.8 27B（ComfyUI v0.38.0）で動作を確認済みです。これらのモデルが持つMTP（投機的デコード）は、テキストのみの入力で出力が崩れたりComfyUIごと落ちたりすることがあるため、このノードでは使いません（`mtp=False`）。また、モデルが `<think>…</think>` の思考を出力した場合は自動で取り除きます。

入力画像をGemma4に「見せて」、それに似た画像を生成するための text-to-image プロンプトを出力するノードです。修正指示を受け付けて反映し、想定する生成モデルや出力形式に合わせてプロンプトを調整します。画像認識→生成は、`Gemma Translate` と同様に**ワークフロー実行（Queue Prompt）時**に走ります。

> 🎬 **動画→動画プロンプト（LTXV / LTX-2 用）**: `video` 入力に動画を接続し（ComfyUI標準の `Load Video` の **VIDEO** 出力、またはVHS系ローダーの **IMAGE**（フレームバッチ）出力のどちらでも可）、`prompt_mode` を `Video description (LTXV)` にすると、動画内容を解析して **LTX-2 / LTXV 向けの text-to-video プロンプト**を生成します。Gemma4のトークナイザにはネイティブの `video=` 経路があり、フレームを時系列として処理します（Qwen3-VLの場合は `video=` が無いため各フレームを個別の静止画として扱うフォールバックになります）。`max_frames` で送るフレーム数を制限できます。抜き出すフレームは**均等割りではなく変化量ベース**（最初と最後＋変化の大きい瞬間）で選ばれ、選んだフレームの位置（秒数、VIDEO入力時のみ）はプロンプト内でモデルに伝えられます。

> 📌 **画像入力なしでも動作**します。その場合は「指示テキストのみ」から画像生成プロンプトを組み立てます（画像認識は行いません）。画像も指示も両方空の場合は空文字を出力します。
>
> ⚠️ **注意**: Gemma-4-E4B は指示への追従能力が限られるため、Danbooruタグ形式や `POSITIVE:` / `NEGATIVE:` 形式を完全に守らないことがあります（テスト用ノードです。崩れた場合もパーサが可能な範囲で復元します）。
>
> ⚠️ **エラー時はジョブが停止します**: 生成や動画デコードでエラーが起きた場合、エラー内容を出力テキストに流し込むのではなく、そのまま例外として送出されます（ComfyUI 上でジョブが失敗し、通常どおりエラーが表示されます）。
>
> 💡 **エラーには原因の推定が付きます**: エラーメッセージには「失敗した段階」「原因の可能性」「元のエラー」が日英併記で出力されます。よくある原因は自動的に判別されます — CLIPLoader の type が `gemma4` 以外（テキスト生成非対応）、vision非対応のテキスト専用モデルに画像・動画を接続、VRAM不足、モデルと入力の不一致、動画のデコード失敗など。CLIP がそもそもテキスト生成に対応していない場合や、画像を受け取れないモデルの場合は、実行前にその旨のエラーで停止します。

![screenshot](examples/gemma_image_prompt.webp)

入力:

| 入力 | 型 | 説明 |
| --- | --- | --- |
| `clip` | CLIP | `CLIPLoader` で読み込んだ vision対応 Gemma4 エンコーダ（必須） |
| `image` | IMAGE | 認識させる画像（任意）。接続すると「似た画像」を生成するプロンプトを作ります。未接続なら指示テキストのみで生成します |
| `video` | VIDEO / IMAGE | 認識させる**動画**（任意）。ComfyUI標準 `Load Video` の **VIDEO** 出力と、VHS系ローダーの **IMAGE**（フレームバッチ）出力の**どちらでも接続できます**（VIDEOの場合はノード内部でフレームに展開します）。接続して `prompt_mode` を `Video description (LTXV)` にすると、**LTX-2 / LTXV 向けの動画内容説明プロンプト**を出力します |
| `instruction` | STRING | 内容修正指示（自由入力。例：`夜にして、雨を降らせる`）。画像認識の結果に上乗せして反映します |

設定:

| 設定 | 選択肢 | 説明 |
| --- | --- | --- |
| `output_format` | `Natural language` / `Danbooru tags` | 出力形式。自然言語の文章か、カンマ区切りのDanbooruタグ列挙か（`Video description (LTXV)` では常に自然言語） |
| `target_model` | `FLUX` / `SDXL` | 想定生成モデル。FLUX→自然言語寄りでネガティブは空。SDXL→ネガティブプロンプトも生成（`Video description (LTXV)` では無視され、ネガティブは常に空） |
| `detail_mode` | `Keep as instructed` / `Expand detail` | 指示以外は変更しない（オブジェクトを増やさない）か、情報量を拡張して要素を増やすか。LTXVモードでは後者で背景の動きや副次的なモーションを増やします |
| `prompt_mode` | `Generate (recreate image)` / `Edit instruction (change description)` / `Video description (LTXV)` | 出力の種類。①似た画像を生成するプロンプト。②**画像編集モデル（Qwen Image Edit等）向け**に「赤い車を青い車に変える」のように**変更前→変更後を明示した編集指示**を出力（変更後の描写だけにしない）。③**LTX-2 / LTXV 向けの text-to-video プロンプト**：1段落・現在形・カメラワーク用語（pans/tracks/pushes in 等）・時系列で literal なモーション記述。ネガティブは空。`video` 入力と併用します |
| `max_length` | INT | 生成する最大トークン数（デフォルト：512） |
| `unload_after` | BOOLEAN | ONで実行後にモデルをVRAMからアンロード（デフォルトOFF） |
| `max_frames` | INT | 動画から抜き出して送る最大フレーム数（デフォルト：8）。VRAM/コンテキストの上限対策で、特にQwen3-VLは各フレームを個別の静止画として扱うため重要です。**均等割りではなく変化量ベース**で選びます：最初と最後のフレームは必ず残し、残りの枠を「直前のフレームからの変化が大きい」箇所（カット・動き出し・カメラワーク）に割り当てるので、止まっている時間が長い動画でも動きのある瞬間を取りこぼしません |

出力:

| 出力 | 型 | 意味 |
| --- | --- | --- |
| `positive` | STRING | ポジティブプロンプト |
| `negative` | STRING | ネガティブプロンプト（FLUX選択時や不要時は空になることがあります） |

> ✅ **動作確認済みモデル**: `gemma4_e4b_it_fp8_scaled.safetensors`

---

# PlamoTranslate-F

- カテゴリ: `PromptPalette-F`
- 表示名: `PlamoTranslate-F`
- クラス: `PlamoTranslate_F`

Preferred Networks の翻訳専用モデル **[pfnet/plamo-3-translate-0.8b](https://huggingface.co/pfnet/plamo-3-translate-0.8b)** を `transformers` でローカル実行する翻訳ノードです。`Gemma Translate` と違って **`CLIPLoader` は不要**で、モデルは**初回実行時に自動ダウンロード**されます（約 1.8 GB、保存先は `ComfyUI/models/LLM/plamo-3-translate-0.8b/`）。翻訳元の言語はモデルが自動判定します（53 言語対応）。翻訳先は日本語 / 英語 / 中国語（簡体字・繁体字）です。

![screenshot](examples/plamo_translate.webp)

> 📌 **実行のしかた**: `Gemma Translate` と同じく **Queue Prompt（ワークフロー実行）時に翻訳が走り**、結果がノードの翻訳欄に表示されます。モデルは一度読み込むと ComfyUI を終了するまで保持されます（`unload_after` で実行ごとに解放できます）。VRAM 使用量は bf16 で約 1.8 GB、翻訳 1 回は 0.3〜1.5 秒程度です。

> ⚠️ **ライセンス**: モデルは [PLaMo Community License](https://huggingface.co/pfnet/plamo-3-translate-0.8b) です。個人・非商用利用は無償ですが、商用利用には条件があります（売上規模に応じて登録または別途契約）。利用前にライセンスを確認してください。

> 🔧 **追加インストール不要**: `transformers` と `huggingface_hub` は ComfyUI 本体の依存関係に含まれています。モデル同梱のトークナイザは `numba` を要求しますが、`numba` が無い／壊れている環境では自動的に純 Python で動作します（速度はプロンプト用途なら十分です）。

| 操作 | 方法 |
| --- | --- |
| 翻訳 | `target_language` を選んで **Queue Prompt**（実行後、翻訳欄に結果が反映されます） |
| 入れ替え | `⇅ 入れ替え` ボタンで元テキストと翻訳テキストを交換 |
| ライブ翻訳 | `Live` を ON にすると、`text` の入力が止まったタイミング（約 0.7 秒後）で自動的に翻訳されます。Queue Prompt は不要です |

> 🆕 **ライブ翻訳（`Live` トグル）**: ON の間だけ、グラフを実行せずにノード単体で翻訳します。`target_language` などの設定を変えたときも再翻訳されます。
> - `text` に**他ノードを接続している間は無効**です（接続された値はグラフ実行時にしか確定しないため）。
> - `Live` の ON/OFF は**ワークフローに保存されます**（ON のまま保存したワークフローは、読み込んだ時点で Live が有効になり、モデルの読み込みと翻訳が始まります）。
> - 日本語入力（IME）の変換中は翻訳を待ちます。生成ジョブの実行中・待機中は、終わってから翻訳します。
> - ライブ翻訳では `unload_after` は毎回は適用されず、**`Live` を OFF にした時点で** `unload_after` が ON ならモデルを解放します。
> - 初回はモデルのダウンロード／読み込みが入るため時間がかかります。状況とエラーはノード下部の `Live status` 欄に表示されます（ジョブは止まりません）。

入力:

| 入力 | 型 | 説明 |
| --- | --- | --- |
| `text` | STRING | 翻訳する元テキスト（言語は自動判定） |
| `target_language` | 選択 | 翻訳先（`Japanese` / `English` / `Chinese (Simplified)` / `Chinese (Traditional)`） |
| `d_tag_mode` | 選択 | `<d>…</d>` ブロック（Minimax H3 用プロンプトなどで使われる）の扱い。`Exclude and restore`（デフォルト）: ブロックの外側だけを翻訳し、ブロックは元の位置にそのまま戻す。`Remove`: ブロックを削除してから翻訳。`Translate as text`: タグごとモデルに渡す |
| `japanese_form` | 選択 | 日本語出力の文体（`Default` / `Polite (です・ます)` / `Plain (だ・である)`）。翻訳先が日本語のときだけ有効 |
| `max_new_tokens` | INT | 生成する最大トークン数（デフォルト: 512） |
| `use_cache` | BOOLEAN | ON（デフォルト）で、同じテキスト・同じ設定の翻訳結果をメモリ内キャッシュから返します（ComfyUI 再起動で消えます） |
| `unload_after` | BOOLEAN | ON で翻訳後にモデルを VRAM から解放します。次回実行時に再読み込み（約 2 秒）します（デフォルト OFF） |
| `device` | 選択 | `auto`: ComfyUI の GPU（bf16）。`cpu`: CPU で実行（fp32、遅いが VRAM を使いません） |

出力:

| 出力 | 型 | 意味 |
| --- | --- | --- |
| `source` | STRING | 入力した元テキスト |
| `translated` | STRING | 翻訳結果 |

`Exclude and restore` の例（英→日）:

```
A cinematic photo of a woman in a red dress <d>standing on a rainy street at night, neon lights</d> looking at the camera.
↓
赤いドレスを着た女性の映画写真 <d>standing on a rainy street at night, neon lights</d> カメラを見てる。
```

ブロックの外側は区間ごとに個別に翻訳されるため、ブロックをまたぐ文脈は失われます。1 文の途中にブロックがある場合は `Translate as text` の方が自然な訳になることがあります。

エラー（ダウンロード失敗・VRAM 不足など）は出力に書き込まず、ノードのエラーとしてワークフローを停止します（原因と対処をメッセージに含めます）。

---

# Node Value Template

- カテゴリ: `PromptPalette-F`
- 表示名: `Node Value Template`
- クラス: `NodeValueTemplate`

ComfyUI標準の `Save Image` ノードの `filename_prefix`（`%KSampler.seed%` のような書式）と同じ要領で、他のノードのウィジェット値を `%ノード名.ウィジェット名%` 形式で文字列に埋め込めるノードです。ノード名には各ノードの **「Node name for S&R」プロパティ**（既定ではクラス名。例：`LoadImage`）またはタイトルが使えます。プロンプトやファイル名にseed・cfg・モデル名などを動的に差し込みたいときに使えます。

![screenshot](examples/nodevaluetemplate_screenshot.png)

入力:

| 入力 | 型 | 説明 |
| --- | --- | --- |
| `template` | STRING | `%ノード名.ウィジェット名%` トークンを含むテキスト。各トークンは、「Node name for S&R」またはタイトルが一致するノードの該当ウィジェットの現在値に置き換えられます |
| `on_missing` | COMBO | 参照先の**ノードまたはウィジェットが存在しない**トークンの扱い。`Leave as-is`（`%...%` のまま残す・デフォルト）／`Empty string`（空文字にする）／`Error (stop the job)`（エラーでジョブを停止） |

出力:

| 出力 | 型 | 意味 |
| --- | --- | --- |
| `text` | STRING | トークンを解決したテキスト |

## 書き方

```
seed=%KSampler.seed%, cfg=%KSampler.cfg%
```

「Node name for S&R」（またはタイトル）が `KSampler` のノードの `seed` / `cfg` ウィジェットの値に置き換わります。

> **🆕 ロケールに依存しない参照（2026-09）**: ComfyUI の表示言語を日本語などに変えるとノードのタイトルは翻訳されます（`Load Image` → `画像を読み込む`）が、各ノードが持つ **「Node name for S&R」プロパティ**（右クリック → プロパティパネルで確認・変更可能。既定値はクラス名 `LoadImage` など）は翻訳されません。トークンはまずこのプロパティで照合し、一致するノードが無いときだけタイトルで照合します（標準の `Save Image` と同じ順序）。`%LoadImage.image%` のように書いておけば、言語設定を変えても解決できます。

## 日付トークン `%date:format%`

ComfyUI標準の `Save Image` と同様に、日付・時刻を埋め込めます。

```
output_%date:yyyy-MM-dd%/%KSampler.seed%
→ output_2026-06-03/12345
```

| トークン | 意味 | 例 |
| --- | --- | --- |
| `yyyy` / `yy` | 年（4桁／2桁） | `2026` / `26` |
| `MM` / `M` | 月（2桁／ゼロ埋めなし） | `06` / `6` |
| `dd` / `d` | 日（2桁／ゼロ埋めなし） | `03` / `3` |
| `hh` / `h` | 時（24時間制） | `09` / `9` |
| `mm` / `m` | 分 | `07` / `7` |
| `ss` / `s` | 秒 | `04` / `4` |

- `%date%` だけ書くと `%date:yyyy-MM-dd%`（＝`yyyy-MM-dd`）として展開されます。
- トークン以外の文字（`-` `_` `/` など）はそのまま残ります。
- 展開は Queue 実行時のブラウザのローカル時刻を使用します。

## 修飾子 `|modifier`

Smarty のように、トークンの値へ修飾子を適用できます。`|` で区切って記述し、複数連結すると左から順に適用されます。日付トークンにも使えます。

```
%LoadImage.image|basename%
→ Cat_photo_01          （値が sub/dir/Cat_photo_01.png の場合）

%LoadImage.image|basename|firstword:'_'%
→ Cat
```

| 修飾子 | 意味 |
| --- | --- |
| `basename` | ファイルパスからディレクトリ名と拡張子を除きます（`/` `\` の両方に対応） |
| `firstword:'_'` | `_` を区切り文字として、最初の単語のみを抽出します |
| `firstword:' '` | スペースを区切り文字として、最初の単語のみを抽出します |
| `firstword` | 区切り文字を省略すると、**スペースまたは `_`**（先に現れた方）で区切ります |
| `trim` | 前後の空白文字を除去します |

- 区切り文字は `'…'` または `"…"` で囲みます。`\n` / `\r` / `\t` はエスケープ表記のまま書けます。
- 区切り文字が値の中に見つからない場合は、値全体をそのまま返します。
- 未知の修飾子を書いた場合は、タイプミスに気づけるようトークン全体を `%...%` のまま残します。

## 値の挿入ヘルパー（モーダル）

トークンを手打ちしなくても、ノード上の **「🔍 ノードの値を挿入…」** ボタンからモーダルを開いて挿入できます。ボタンとモーダルの表示言語は、ComfyUI の言語設定が日本語のときは日本語、それ以外のときは英語になります。

1. プルダウンから対象を選択します。一覧には **「📅 日付フォーマット」** 項目と、ウィジェットを持つ各ノード（自ノードは除外）が並びます。ノードは「Node name for S&R」の値で表示され、タイトルが異なる場合は `LoadImage  (画像を読み込む)` のように括弧内にタイトルを併記します
2. 選択に応じて下のリストが切り替わります:
   - **ノードを選択** → そのノードのウィジェット名と現在値の一覧
   - **「📅 日付フォーマット」を選択** → `%date:…%` のサンプル（`yyyy-MM-dd`、`yyyy-MM-dd_hh-mm-ss` など）とライブプレビューの一覧
3. 挿入したい行をクリックして選択（ダブルクリックで即挿入＆モーダル維持）
4. 必要なら **「修飾子」** のプルダウンから修飾子を選び、**「＋ 追加」** で連結します（`firstword` のときだけ区切り文字の入力欄が表示されます）。追加した修飾子はチップとして並び、`✕` で個別に削除できます。プレビュー欄には完成形のトークンが表示されます
5. **「挿入」ボタン**で、`template` のカーソル位置にトークンを挿入

参照できるノードが無くても、プルダウンの「日付フォーマット」項目は常に利用できます。

![screenshot](examples/nodevaluetemplate_screenshot2.png)

## 仕組みと注意点

- **トークンの解決はフロントエンド**（`web/node_value_template.js`）が Queue 実行直前に行い、解決済みの文字列をバックエンドへ送信します。`template` ウィジェット自体は元の `%...%` 表記のまま残ります（標準の `Save Image` と同じ仕組み）。
- **照合順序は「Node name for S&R」→ タイトル**です（標準の `Save Image` と同じ）。まず「Node name for S&R」が一致するノードを探し、無ければタイトル（未設定なら表示名）で探します。どちらも複数一致した場合は最初に見つかったものを使用します。
- 同じ種類のノードが複数あると「Node name for S&R」も同じ値（例：`KSampler`）になります。区別したいときは、プロパティパネルで各ノードの「Node name for S&R」を `Sampler_B` のように付け替えるか、タイトルで参照してください（ただしタイトルが他ノードの「Node name for S&R」と同じ文字列だとそちらが優先されます）。
- 挿入ヘルパーは、そのトークンが確実にそのノードへ解決される名前だけを候補に出します（同名の 2 つ目以降は S&R 名では出さず、タイトルで到達できる場合のみタイトルで出します）。
- 参照できるのは**ウィジェット値**のみです（出力値やメタ情報は対象外）。
- 最初の `.` でノード名とウィジェット名を分割するため、ノード名（S&R 名・タイトル）に `.` を含む場合は非対応です（`Save Image` と同じ制約）。
- 解決できなかったトークン（ノードやウィジェットが見つからない場合）は、タイプミスに気づけるよう `%...%` のまま残します。
- **`on_missing` で挙動を変更できます**:
  - `Empty string` — 参照先のノードまたはウィジェットが見つからないトークンは空文字になります（修飾子付きでも空文字）。外すことがあるノードを参照するテンプレート向けです。値は解決できたが修飾子が未知の場合は `%...%` のまま残ります。
  - `Error (stop the job)` — 解決できないトークン（ノード・ウィジェットが見つからない、または未知の修飾子）が 1 つでもあると、このノードがエラーになりジョブが停止します。エラーメッセージに該当トークンが表示されます。停止するのはこのノードの実行時点なので、それより前に実行されるノードは動きます。
- フロントエンドJSが読み込まれない環境では、`template` をそのまま素通しします（トークン未解決）。

# Metadata Viewer-F

- カテゴリ: `Prompt Palette-F`
- 入力: `image`（IMAGE・任意） / 出力: なし（表示専用ノード）

画像や動画に埋め込まれたメタデータを、**グラフを実行せずに**その場で確認するためのビューアです。ノードにファイルをドラッグ＆ドロップするか、`📂 開く…` ボタンで選択します。解析はすべてブラウザ内で行われ、ファイルはサーバーにアップロードされません。

## グラフ実行結果のメタデータを確認する（`image` 入力）

🆕 `image` 入力に画像をつないでグラフを実行すると、**その実行で保存画像に埋め込まれるメタデータ**（`prompt`・`workflow` など）がノードに表示されます。保存した PNG をドロップし直さなくても、最終結果のメタデータをその場で確認できます。

- 表示されるのは、ComfyUI 標準の `Save Image` が埋め込むのと同じ内容です（実行時の `prompt` と、`workflow` などの `extra_pnginfo`）。Node Value Template などが実行時に書き換えた後の値が入ります
- 画像テンソル自体はメタデータを持たないため、**他のカスタム保存ノードが独自に書き込む情報**（A1111 形式の `parameters` など）は表示されません。それを確認したい場合は、保存されたファイルをドロップしてください
- バッチの場合は 1 枚目をサムネイルにします（メタデータは全枚共通です）。ファイル名欄に `⚡ 実行結果 [1/4]` のように表示されます
- 確認用の PNG は ComfyUI の一時フォルダ（`temp`）に書き出されます。出力フォルダには何も保存しません
- ComfyUI を `--disable-metadata` で起動している場合は、`Save Image` と同じく何も埋め込まれず、その旨を表示します
- `image` をつながない場合、このノードは実行されても何もしません（ドロップで表示した内容もそのまま残ります）

## 対応形式

| 種類 | 形式 | 読み取る情報 |
|---|---|---|
| 画像 | PNG / APNG | `tEXt` / `zTXt` / `iTXt`（`parameters`・`prompt`・`workflow` など）、EXIF |
| 画像 | JPEG | EXIF（`UserComment` など）、XMP、コメント |
| 画像 | WebP | EXIF（ComfyUI の `prompt:` / `workflow:`）、XMP、アニメーション情報 |
| 画像 | GIF | コメント、フレーム数 |
| 動画 | MP4 / MOV | コンテナのメタデータ（ComfyUI の `prompt` / `workflow`、VHS の `comment` など）、トラック情報 |
| 動画 | WebM / MKV | タグ、トラック情報 |

## 表示内容

- **サムネイルとファイル情報** — 形式・解像度・ファイルサイズ・フレーム数・再生時間・コーデックなど。サムネイルはクリックで拡大表示を切り替え
  - アニメーション画像（APNG / アニメーション WebP / GIF）には `▶ アニメーション` バッジとフレーム数を表示（サムネイルはそのまま動きます）
  - 動画は先頭フレームをサムネイルにします（再生機能はありません）
- **概要** — モデル、サンプリング設定（Seed / Steps / CFG / Sampler / Scheduler / Size / Denoise）、LoRA、ポジティブ / ネガティブプロンプトを読みやすくまとめたもの。ComfyUI（`prompt`）、A1111 / Forge（`parameters`）、NovelAI などのフラットな JSON に対応
- **埋め込みメタデータ** — 見つかった項目をそのまま一覧。JSON の項目（ワークフローなど）は 3 通りで表示できます
  - `ツリー` — 折りたたみ可能なツリー。文字列は**エスケープを解除した状態**（`\n` → 改行、`\"` → `"`）で表示。文字列の中身がさらに JSON の場合は `{ }` ボタンで展開
  - `テキスト` — プロンプトなど長めの文字列だけを、JSON 内の場所つきで一覧
  - `生データ` — 整形した JSON

## コピー

- 概要の `全てコピー` で、ファイル情報と概要をまとめてテキストでコピー
- プロンプト・LoRA・各メタデータ項目には個別の `コピー` ボタン
- ツリーの各行にマウスを乗せると `⧉` ボタンが現れます。**文字列はデコード済みのテキスト**、オブジェクト / 配列は整形した JSON としてコピーされます
- 表示されているテキストはマウスで選択して `Ctrl+C` でもコピーできます

## 注意点

- 表示専用です。読み込んだ内容はワークフローに保存されず、ワークフローを開き直すと空に戻ります
- ノード上にドロップした場合、ComfyUI 本体の「画像からワークフローを読み込む」動作は行われません（ノードの外にドロップすれば従来どおり読み込まれます）
- 概要は埋め込まれた情報からの推定です。複雑なワークフローでは一部の値が拾えない / 最初のサンプラーの値になることがあります。正確な内容は「埋め込みメタデータ」で確認してください
- AVIF / HEIF は形式の判別のみで、メタデータの読み取りには対応していません

# 関連

[Claude CodeでComfyUIのカスタムノードを改造してみた - ふぁメモ](https://fa.hatenadiary.jp/entry/20250921/1758380400)

[【ComfyUI】細々としたノードを作る - ふぁメモ](https://fa.hatenadiary.jp/entry/20260604/1780560190)

# 実験ノード用モデル

`pfnet/plamo-3-translate-0.8b`（PlamoTranslate-F が `ComfyUI/models/LLM/plamo-3-translate-0.8b/` へ自動ダウンロード） [huggingface pfnet/plamo-3-translate-0.8b](https://huggingface.co/pfnet/plamo-3-translate-0.8b)

`gemma4_e4b_it_fp8_scaled.safetensors` [huggingface Comfy-Org/gemma-4](https://huggingface.co/Comfy-Org/gemma-4/resolve/main/text_encoders/gemma4_e4b_it_fp8_scaled.safetensors)

---

# ComfyUI PromptPalette-F

A custom node for ComfyUI that makes prompt editing easier by allowing phrase switching with just mouse operations

### Node list

| Node | Description |
|---|---|
| [PromptPalette-F](#comfyui-promptpalette-f-1) | Prompt editor with checkbox toggles, weight adjustment and group batch control |
| [Simple Multi Concat Text](#simple-multi-concat-text-node) | Joins up to 5 text inputs with a separator |
| [Simple Key Value JSON](#simple-key-value-json-node) | Builds a flat JSON object from key / value text pairs (for handing labeled text to an LLM) |
| [Simple Cast Numbers to String](#simple-cast-numbers-to-string-node) | Joins up to 4 numbers into one string with a separator (`1024x768`, `16:9`, …) |
| [Get First Word](#get-first-word-node) | Returns the text before a stop word (literal or regex) |
| [Get First Word (List)](#get-first-word-list-node) | Applies Get First Word to every item of a LIST |
| [Prompt Tabs](#prompt-tabs-node) | Holds any number of named prompt tabs and outputs the active one |
| [Prompt Tabs + Translate](#prompt-tabs--translate-node) | Prompt Tabs with a source/translated pair per tab and instant translate buttons (googletrans) |
| [Gemma Translate](#gemma-translate-node-experimental) | Translates at execution time with a Gemma4 / Qwen3-VL loaded by CLIPLoader |
| [Gemma Image Prompt](#gemma-image-prompt-node-experimental) | Analyzes an image or video with Gemma4 / Qwen3-VL and writes a text-to-image prompt |
| [PlamoTranslate-F](#plamotranslate-f-node) | Local translation with the PLaMo translate model (auto-download); supports live translation while typing |
| [Node Value Template](#node-value-template-node) | Replaces `%NodeName.widget%` tokens with other nodes' current widget values |
| [Metadata Viewer-F](#metadata-viewer-f-node) | Drop an image / video to read its embedded metadata (prompt, workflow, …) without running the graph; wire `image` to check a run's result too |

![Example](examples/example-alt01.png)

## Features

- **Toggle phrases** with checkboxes
- **Adjust phrase weights** using +/- buttons
- **Group batch control** using `[groupname]` tags to control multiple phrases at once
- **Prefix input** to combine with generated text
- **Custom separator** for joining phrases (default: comma + space)
- **Output** as properly formatted text with custom separators

## Installation

1. Clone into the `custom_nodes` directory of ComfyUI

```bash
cd ComfyUI/custom_nodes
git clone https://github.com/id-fa/ComfyUI-PromptPalette-F prompt-palette-f
cd prompt-palette-f
pip install -r requirements.txt
```

2. Restart ComfyUI

## Usage

1. **Add the node**: Add the `PromptPalette-F` node to your workflow
2. **Edit text**:
   - Click the **Edit** button to switch to edit mode
   - Enter one phrase per line
   - Click the **Save** button to complete editing
3. **Control phrases**:
   - **Toggle checkboxes** in display mode to enable/disable phrases
   - **Adjust phrase weights** using +/- buttons
   - **Use group buttons** for batch control of entire groups
4. **Set custom separator** (optional):
   - Configure the separator field to join phrases (default: `, `)
   - Use empty string for no separator/spacing
5. **Add description comments** (optional):
   - Start lines with `#` to add descriptive comments
   - Comments appear above the following phrase as explanatory text
6. **Output**:
   - Selected phrases are output with the configured separator

## Advanced Usage

### Comment Types

- **Toggle comments (`//`)**: Lines starting with `//` are toggled off by default
- **Description comments (`#`)**: Lines starting with `#` appear as explanatory text above the next phrase

### Group Functionality

- **Basic usage**: Add `[groupname]` at the end of lines to create groups
- **Multiple groups**: One phrase can belong to multiple groups (e.g., `[nature][style1]`)
- **Group controls**: Group buttons appear at the top of the node for batch control
- **Escaping**: Use `\[` and `\]` to output literal brackets

#### Group Usage Example:
```
beautiful landscape [nature-warm1]
sunset colors [nature-warm2]
// character design [char1]
anime girl [char1][char2]
high quality
model \[v2.1\] settings [model21]
```

**Output** (when all groups are active):
```
beautiful landscape, sunset colors, anime girl, high quality, model [v2.1] settings
```

### Settings

In Nodes 2.0 mode these appear as short labels in the edit-mode options row. The parenthesized name is what shows up in that UI.

- **text** — main input text (one phrase per line)
- **prefix** — text prepended before the body (for chaining multiple nodes)
- **separator** (`Sep`) — separator used to join phrases (default: `, `)
- **trailing_separator** (`Trail`) — also append the separator after the last phrase
- **separator_newline** (`Sep NL`) — append a newline after each separator
- **add_newline** (`End NL`) — append a newline at the very end of the output
- **prefix_separator** (`Prefix Sep`) — insert `separator` between `prefix` and the body (default OFF; when OFF, `prefix + body` is concatenated as-is)
- **empty_when_no_selection** (`Empty if no sel`) — when no phrase is selected, return Python `None` for all three outputs (text / selected_text / selected_list). `prefix` and trailing newlines are NOT emitted. Intended for downstream switches that check `value is None` (e.g. [rgthree Any Switch](https://github.com/rgthree/rgthree-comfy)) to route to a different input when nothing is selected (default OFF)

---

## Simple Multi Concat Text Node

- Category: `PromptPalette-F`
- Display name: `Simple Multi Concat Text`
- Class: `SimpleMultiConcatText`

A UI-less utility node that joins up to 5 text inputs with a separator. Useful for combining the outputs of multiple `PromptPalette-F` nodes, among other things.

Inputs:

| Input | Type | Description |
| --- | --- | --- |
| `text1`–`text5` | STRING | Texts to join (all wire-only slots. Unconnected / empty / None inputs are automatically filtered out, so you never get runs of separators like `a,,b`) |
| `separator` | STRING | Separator used when joining (default: `""`, empty string). `\n` (newline), `\t` (tab) and `\r` (carriage return) typed here are read as that character |
| `separator_newline` | BOOLEAN | When ON, append a newline after the separator. Works even when `separator=""`, in which case inputs are joined line-by-line with just a newline (default OFF) |
| `add_newline` | BOOLEAN | When ON, append a newline at the end of the output. Skipped when there are no valid inputs (default OFF) |
| `unescape_inputs` | BOOLEAN | When ON, `\n`, `\t` and `\r` inside `text1`–`text5` are also read as newline / tab / carriage return. Leave it OFF for text that uses real backslashes, such as Windows paths or regular expressions (default OFF) |

Output:

| Output | Type | Meaning |
| --- | --- | --- |
| `text` | STRING | The valid inputs joined with the separator |

---

## Simple Key Value JSON Node

- Category: `PromptPalette-F`
- Display name: `Simple Key Value JSON`
- Class: `SimpleKeyValueJson`

A UI-less utility node that builds a simple JSON object such as `{"key1": "value1", "key2": "value2"}` from key / value text pairs. Intended for handing labeled text to an LLM. Values are text only and there is no nesting.

Inputs:

| Input | Type | Description |
| --- | --- | --- |
| `key1`–`key5` | STRING | Key (label) of each pair. Surrounding whitespace is trimmed. A pair with an empty key is left out |
| `value1`–`value5` | STRING | Value of each pair (multiline). Type it, or wire another node's STRING into the text field. A non-string value is converted to a string |
| `skip_empty_values` | BOOLEAN | When ON, pairs whose value is empty (or whitespace only) are left out (default OFF: emitted as `"key": ""`) |
| `pretty` | BOOLEAN | When ON, the JSON is indented over several lines (default OFF: one line) |

Output:

| Output | Type | Meaning |
| --- | --- | --- |
| `json` | STRING | The JSON text. Line breaks and `"` are escaped as JSON; non-ASCII text is kept as-is (no `\uXXXX`). `{}` when no pair is filled in |

- When the same key appears more than once, it keeps its first position and takes the last value

---

## Simple Cast Numbers to String Node

- Category: `PromptPalette-F`
- Display name: `Simple Cast Numbers to String`
- Class: `SimpleCastNumbersToString`

A UI-less utility node that joins up to 4 numbers into one string with a separator: `1024` and `768` joined with `x` give `1024x768`, `16` and `9` joined with `:` give `16:9`. A single wired number works too; it is then just converted to text.

Inputs:

| Input | Type | Description |
| --- | --- | --- |
| `number1`–`number4` | INT / FLOAT | Numbers to join (all wire-only slots; both INT and FLOAT can be wired). Unconnected slots are skipped and the rest are joined in slot order |
| `separator` | STRING | Text placed between the numbers (default: `,`). Any string such as `x` or `:` works. `\n` (newline), `\t` (tab) and `\r` (carriage return) typed here are read as that character |
| `max_decimals` | INT | Maximum number of decimal places a FLOAT is rounded to (0–15, default `6`). Trailing zeros are dropped (`1.50` → `1.5`, `2.0` → `2`). INT values are never changed |

Output:

| Output | Type | Meaning |
| --- | --- | --- |
| `text` | STRING | The numbers joined with the separator. Empty when nothing is wired |

---

## Get First Word Node

- Category: `PromptPalette-F`
- Display name: `Get First Word`
- Class: `GetFirstWord`

A UI-less utility node that returns the portion of the input text before the first occurrence of a stop word. Useful for extracting the first word, or for generating filenames / folder names from a prompt.

Inputs:

| Input | Type | Description |
| --- | --- | --- |
| `text` | STRING | Input text (wire-only slot) |
| `stop_word` | STRING | Output everything before the first occurrence of this string (default: `,`). In literal mode the escape sequences `\n` `\r` `\t` are expanded, so you can specify newlines/tabs from the single-line widget |
| `use_regex` | BOOLEAN | When ON, interpret `stop_word` as a regular expression. Invalid patterns return the whole text (never raises). Escape expansion is skipped when ON (default OFF) |
| `trim` | BOOLEAN | Strip leading/trailing whitespace and newlines from the result (default ON) |
| `remove_invalid_filename_chars` | BOOLEAN | Remove characters Windows forbids in filenames (`<>:"/\|?*` and control chars) plus trailing dots/spaces (default OFF) |
| `add_trailing_slash` | BOOLEAN | Append a `/` so the result can be used as a folder path. Skipped when the result is empty (default OFF) |

An empty `stop_word` returns the whole text.

Output:

| Output | Type | Meaning |
| --- | --- | --- |
| `text` | STRING | The portion before the stop word |

---

## Get First Word (List) Node

- Category: `PromptPalette-F`
- Display name: `Get First Word (List)`
- Class: `GetFirstWordList`

A UI-less utility node that applies the `Get First Word` transform to every element of a LIST input. Pairs well with the `selected_list` output of `PromptPalette-F`.

Inputs:

| Input | Type | Description |
| --- | --- | --- |
| `items` | LIST | The list to process (wire-only slot) |
| `stop_word` / `use_regex` / `trim` / `remove_invalid_filename_chars` / `add_trailing_slash` | — | Same settings as `Get First Word` (applied to each element) |
| `text_separator` | STRING | Separator used to join the results in the `text` output (default: `, `). Does not affect the `list` output |

Outputs:

| Output | Type | Meaning |
| --- | --- | --- |
| `text` | STRING | The per-element results joined with `text_separator` |
| `list` | LIST | The list of per-element results (raw; unaffected by the separator) |

---

## Prompt Tabs Node

- Category: `PromptPalette-F`
- Display name: `Prompt Tabs`
- Class: `PromptTabs`

A notepad-style text node that keeps **any number of named prompt tabs** in a single box and outputs the text of the currently-active tab. Switch tabs to keep alternate prompts around without deleting them — handy when experimenting and you want to jump back to an earlier prompt.

| Action | How |
| --- | --- |
| Switch tab | Click the tab |
| Add tab | Click `+` (tabs can grow without limit; they wrap onto multiple rows) |
| Rename tab | Double-click the tab |
| Delete tab | Click the `×` on the tab — asks for confirmation first (at least one tab always remains) |

Outputs:

| Output | Type | Meaning |
| --- | --- | --- |
| `text` | STRING | The content of the active tab |
| `label` | STRING | The name of the active tab (`Tab 1`, `Tab 2`, or whatever you renamed it to) |

> 💡 The active tab's name is also kept in a hidden widget named `label`, so a `Node Value Template` node can read it as `%PromptTabs.label%` without a wire.

This node ships a small JavaScript widget (in `web/`), so it needs a ComfyUI version that loads custom-node frontends. If the frontend fails to load it degrades to a plain multiline text box.

---

## Prompt Tabs + Translate Node

- Category: `PromptPalette-F`
- Display name: `Prompt Tabs + Translate`
- Class: `PromptTabsTranslate`

A translation-enabled variant of `Prompt Tabs`. Each tab holds **two independently-editable fields** — a **source** prompt and its **translation** — and both can be edited freely. Three buttons (`🇯🇵 日本語に翻訳` / `🇬🇧 英語に翻訳` / `🇨🇳 中国語に翻訳`, i.e. translate to Japanese / English / Chinese) translate the source into that language and drop the result into the translated field, which you can then tweak by hand.

Translation runs **immediately on button click** (you don't have to queue the workflow). It uses `googletrans` (listed in `requirements.txt`), so no API key is needed.

| Action | How |
| --- | --- |
| Switch tab | Click the tab |
| Add tab | Click `+` |
| Rename tab | Double-click the tab |
| Delete tab | Click the `×` on the tab (asks for confirmation; at least one tab always remains) |
| Translate | Click a target-language button (translates the source into the translated field) |

Outputs:

| Output | Type | Meaning |
| --- | --- | --- |
| `source` | STRING | The active tab's source text |
| `translated` | STRING | The active tab's translated text |
| `label` | STRING | The name of the active tab |

> 💡 The active tab's name is also kept in a hidden widget named `label`, so a `Node Value Template` node can read it as `%PromptTabsTranslate.label%` without a wire.

---

## Gemma Translate Node (experimental)

- Category: `PromptPalette-F`
- Display name: `Gemma Translate`
- Class: `GemmaTranslate`

> ⚠️ **This is an experimental node.** It uses the **text-generation (LLM) capability** of the Gemma4 text encoder recently added to ComfyUI, so it **requires ComfyUI v0.21.0 or later**. On older versions the node still appears and registers, but running it returns an error string instead of a translation (it does not affect the other nodes).

Unlike `Prompt Tabs + Translate` (which uses `googletrans`), this node translates with a **local Gemma4 LLM**. Wire a Gemma4 model loaded by a `CLIPLoader` into the `clip` input; translation uses the same generation pipeline as ComfyUI's built-in `TextGenerate` node (`clip.tokenize` → `clip.generate` → `clip.decode`). Everything runs locally — no external service.

Place the model in `ComfyUI/models/text_encoders/`.

> ✅ **Confirmed working model**: `gemma4_e4b_it_fp8_scaled.safetensors` (currently verified to work).

> 🆕 **Qwen3-VL support (ComfyUI v0.26.0+):** ComfyUI v0.26.0 added support for Qwen's VL models, so you can also use **Qwen3-VL** in place of Gemma4 in exactly the same way (load it with a `CLIPLoader` and wire it into the `clip` input). No code changes are required — this is verified to work. Using Qwen3-VL requires **ComfyUI v0.26.0 or later**.
>
> 🆕 **Qwen3.5 / 3.6 / 3.8 support:** models that ComfyUI loads through its Qwen3.5 family (Qwen3.5, 3.6, 3.8) work the same way; verified with Qwen3.8 27B on ComfyUI v0.38.0. Their MTP (speculative decoding) head can garble text-only output or abort ComfyUI, so this node does not use it (`mtp=False`). A `<think>…</think>` reasoning block, if the model emits one, is stripped automatically.

> 📌 **How it runs:** because the model only exists during workflow execution, this node cannot translate instantly on a button click like `Prompt Tabs + Translate`. Translation runs **when you Queue Prompt**, and the result appears in the node's translated field. It needs a connected CLIP, so it can't run on its own (intended for a dedicated translation workflow).

| Action | How |
| --- | --- |
| Translate | Pick a `target_language` and **Queue Prompt** (the result fills the translated field after execution) |
| Swap | The `⇅ 入れ替え` button swaps the source and translated text |

Inputs:

| Input | Type | Description |
| --- | --- | --- |
| `clip` | CLIP | A Gemma4 encoder loaded by a `CLIPLoader` (required) |
| `text` | STRING | The source text to translate |
| `target_language` | choice | Language to translate into (`English` / `Japanese` / `Chinese`) |
| `max_length` | INT | Maximum number of tokens to generate (default: 512) |
| `unload_after` | BOOLEAN | When ON, unload models from VRAM after translating (`unload_all_models`). Useful for a dedicated translation workflow; affects the whole ComfyUI session's model cache (default OFF) |

Outputs:

| Output | Type | Meaning |
| --- | --- | --- |
| `source` | STRING | The source text you entered |
| `translated` | STRING | The translation (code fences, a leading `Translation:` label, and surrounding quotes are stripped) |

---

## Gemma Image Prompt Node (experimental)

- Category: `PromptPalette-F`
- Display name: `Gemma Image Prompt`
- Class: `GemmaImagePrompt`

> ⚠️ **This is an experimental node.** Like `Gemma Translate` it uses Gemma4 text generation, so it **requires ComfyUI v0.21.0 or later** — and additionally a **vision-capable Gemma4 model**.

> 🆕 **Qwen3-VL support (ComfyUI v0.26.0+):** ComfyUI v0.26.0 added support for Qwen's VL models, so you can also use **Qwen3-VL** (which is vision-capable) in place of the vision Gemma4 model in exactly the same way (load it with a `CLIPLoader` and wire it into the `clip` input). No code changes are required — this is verified to work. Using Qwen3-VL requires **ComfyUI v0.26.0 or later**.
>
> 🆕 **Qwen3.5 / 3.6 / 3.8 support:** models that ComfyUI loads through its Qwen3.5 family (Qwen3.5, 3.6, 3.8) work the same way; verified with Qwen3.8 27B on ComfyUI v0.38.0. Their MTP (speculative decoding) head can garble text-only output or abort ComfyUI, so this node does not use it (`mtp=False`). A `<think>…</think>` reasoning block, if the model emits one, is stripped automatically.

Shows an input image to Gemma4 and writes a text-to-image prompt that would generate a visually similar image. It applies your free-form modification instructions and adjusts the prompt for the intended generation model and output style. As with `Gemma Translate`, the analysis/generation runs **when you Queue Prompt**.

> 🎬 **Video → video prompt (for LTXV / LTX-2):** Wire a video into the `video` input — either the **VIDEO** output of ComfyUI's core `Load Video`, or an **IMAGE** frame batch from a VHS-style loader — set `prompt_mode` to `Video description (LTXV)`, and the node analyzes the clip and writes a **text-to-video prompt for LTX-2 / LTXV**. Gemma4's tokenizer has a native `video=` path that processes the frames as a temporal sequence (Qwen3-VL has no `video=` kwarg, so it falls back to treating each frame as a separate still). Use `max_frames` to cap how many frames are sent. The frames are chosen **by change, not by even spacing** (first + last + the biggest changes), and where they sit in the clip (in seconds, when the input is a VIDEO) is stated to the model in the request.

> 📌 **Works without an image too** — in that case the prompt is built from the instruction text alone (no image analysis). If both the image and the instruction are empty, it outputs empty strings.
>
> ⚠️ **Note:** Gemma-4-E4B has limited instruction-following, so it may not perfectly honor the Danbooru-tag format or the `POSITIVE:` / `NEGATIVE:` output contract (this is a test node; the parser recovers what it can).
>
> ⚠️ **Errors stop the job:** if generation or video decoding fails, the exception propagates instead of being written into the output text — the run fails and ComfyUI reports the error as usual.
>
> 💡 **Errors come with a likely cause:** the message states the stage that failed, the likely cause, and the original error (JA + EN). The common ones are detected automatically — a CLIPLoader type other than `gemma4` (no text generation), an image/video wired into a text-only model, out of VRAM, a model/input mismatch, or a video that could not be decoded. If the CLIP cannot generate text at all, or cannot take an image, the node fails with that explanation before it even starts.

Inputs:

| Input | Type | Description |
| --- | --- | --- |
| `clip` | CLIP | A vision-capable Gemma4 encoder loaded by a `CLIPLoader` (required) |
| `image` | IMAGE | Image to analyze (optional). When connected, the prompt recreates a similar image; when not, it is built from the instruction text alone |
| `video` | VIDEO / IMAGE | Video to analyze (optional). Accepts **both** the VIDEO output of ComfyUI's core `Load Video` (expanded to frames inside the node) and an IMAGE frame batch from a VHS-style loader. Connect it and set `prompt_mode` to `Video description (LTXV)` to produce a **text-to-video prompt for LTX-2 / LTXV** describing the clip |
| `instruction` | STRING | Free-form modification instructions (e.g. `make it night, add rain`), applied on top of the image analysis |

Settings:

| Setting | Choices | Description |
| --- | --- | --- |
| `output_format` | `Natural language` / `Danbooru tags` | Output style: fluent sentences, or a comma-separated list of Danbooru tags (always natural language in `Video description (LTXV)`) |
| `target_model` | `FLUX` / `SDXL` | Intended model. FLUX → natural language, negative left empty. SDXL → also produces a negative prompt (ignored in `Video description (LTXV)`, which always leaves the negative empty) |
| `detail_mode` | `Keep as instructed` / `Expand detail` | Change only what's requested (add no objects), or enrich the scene with extra detail. In LTXV mode, Expand detail adds background action and secondary motion |
| `prompt_mode` | `Generate (recreate image)` / `Edit instruction (change description)` / `Video description (LTXV)` | What to output. Generate → a prompt that recreates a similar image. Edit instruction → for **image-editing models (e.g. Qwen Image Edit)**, a "change X into Y" instruction that states **both the original element and what it becomes** (not just the final result). Video description (LTXV) → a **text-to-video prompt for LTX-2 / LTXV**: one flowing paragraph, present tense, explicit camera moves (pans/tracks/pushes in), chronological literal motion; negative left empty. Pair it with the `video` input |
| `max_length` | INT | Maximum number of tokens to generate (default: 512) |
| `unload_after` | BOOLEAN | Unload models from VRAM after running (default OFF) |
| `max_frames` | INT | Max number of frames taken from the video before sending to the model (default: 8). Caps VRAM/context — especially important for Qwen3-VL, which treats every frame as a separate still. Frames are picked **by how much changed, not evenly**: the first and last frame are always kept and the remaining budget goes to the biggest changes (cuts, the start of a motion, camera moves), so a clip that holds still and then does one thing does not lose that one thing |

Outputs:

| Output | Type | Meaning |
| --- | --- | --- |
| `positive` | STRING | The positive prompt |
| `negative` | STRING | The negative prompt (may be empty for FLUX or when not needed) |

> ✅ **Confirmed working model**: `gemma4_e4b_it_fp8_scaled.safetensors`

---

## PlamoTranslate-F Node

- Category: `PromptPalette-F`
- Display name: `PlamoTranslate-F`
- Class: `PlamoTranslate_F`

A translation node that runs Preferred Networks' translation-only model **[pfnet/plamo-3-translate-0.8b](https://huggingface.co/pfnet/plamo-3-translate-0.8b)** locally through `transformers`. Unlike `Gemma Translate` it needs **no `CLIPLoader`**: the model is **downloaded automatically on first use** (about 1.8 GB, into `ComfyUI/models/LLM/plamo-3-translate-0.8b/`). The source language is detected by the model (53 languages); the target is Japanese / English / Chinese (Simplified or Traditional).

> 📌 **How it runs:** like `Gemma Translate`, translation runs **when you Queue Prompt**, and the result appears in the node's translated field. Once loaded, the model stays in memory until ComfyUI exits (turn on `unload_after` to free it after every run). It uses about 1.8 GB of VRAM in bf16 and one translation takes roughly 0.3–1.5 s.

> ⚠️ **License:** the model is released under the [PLaMo Community License](https://huggingface.co/pfnet/plamo-3-translate-0.8b). Personal / non-commercial use is free; commercial use has conditions (registration or a separate agreement depending on revenue). Check the license before use.

> 🔧 **Nothing extra to install:** `transformers` and `huggingface_hub` are ComfyUI core dependencies. The model's bundled tokenizer asks for `numba`, but when `numba` is missing or broken the node runs it in pure Python automatically (fast enough for prompt-sized text).

| Action | How |
| --- | --- |
| Translate | Pick a `target_language` and **Queue Prompt** (the result fills the translated field after execution) |
| Swap | The `⇅ 入れ替え` button swaps the source and translated text |
| Live translation | Turn `Live` ON and the text is translated automatically once you stop typing (about 0.7 s). No Queue Prompt needed |

> 🆕 **Live translation (`Live` toggle):** while ON, the node translates on its own without running the graph. Changing `target_language` or another setting re-translates too.
> - **Inactive while another node is wired into `text`** (a wired value only exists at graph execution).
> - The `Live` ON/OFF state is **saved with the workflow** (a workflow saved with Live ON starts Live as soon as it is loaded, which loads the model and translates).
> - Waits while an IME composition is in progress, and while a generation job is running or queued.
> - `unload_after` is not applied after every live translation; the model is unloaded **when `Live` is switched OFF** if `unload_after` is ON.
> - The first translation includes the model download / load. Progress and errors are shown in the `Live status` field at the bottom of the node (no job is stopped).

Inputs:

| Input | Type | Description |
| --- | --- | --- |
| `text` | STRING | The source text (language auto-detected) |
| `target_language` | choice | Target language (`Japanese` / `English` / `Chinese (Simplified)` / `Chinese (Traditional)`) |
| `d_tag_mode` | choice | How to treat `<d>…</d>` blocks (used in Minimax H3 style prompts). `Exclude and restore` (default): translate only the text outside the blocks and put each block back untouched at its original position. `Remove`: drop the blocks, then translate. `Translate as text`: send everything, tags included, to the model |
| `japanese_form` | choice | Politeness of Japanese output (`Default` / `Polite (です・ます)` / `Plain (だ・である)`). Only applies when the target is Japanese |
| `max_new_tokens` | INT | Maximum number of tokens to generate (default: 512) |
| `use_cache` | BOOLEAN | When ON (default), the same text with the same settings is answered from an in-memory cache (cleared when ComfyUI restarts) |
| `unload_after` | BOOLEAN | When ON, the model is unloaded from VRAM after translating and reloaded on the next run (about 2 s). Default OFF |
| `device` | choice | `auto`: ComfyUI's GPU (bf16). `cpu`: run on the CPU (fp32; slower, uses no VRAM) |

Outputs:

| Output | Type | Meaning |
| --- | --- | --- |
| `source` | STRING | The source text you entered |
| `translated` | STRING | The translation |

`Exclude and restore` example (EN → JA):

```
A cinematic photo of a woman in a red dress <d>standing on a rainy street at night, neon lights</d> looking at the camera.
↓
赤いドレスを着た女性の映画写真 <d>standing on a rainy street at night, neon lights</d> カメラを見てる。
```

The text outside the blocks is translated segment by segment, so context does not carry across a block. When a block sits in the middle of a sentence, `Translate as text` may give a more natural result.

Errors (download failure, out of VRAM, …) are not written into the output; they stop the workflow as a node error whose message names the likely cause and fix.

---

## Node Value Template Node

- Category: `PromptPalette-F`
- Display name: `Node Value Template`
- Class: `NodeValueTemplate`

A string node that lets you embed **other nodes' widget values** using `%NodeName.widget%` tokens, exactly like ComfyUI's built-in `Save Image` `filename_prefix` substitution (e.g. `%KSampler.seed%`). `NodeName` is the node's **"Node name for S&R" property** (defaults to the class name, e.g. `LoadImage`) or its title. Handy when you want to splice a seed, cfg, model name, etc. into a prompt or filename dynamically.

Inputs:

| Input | Type | Description |
| --- | --- | --- |
| `template` | STRING | Text containing `%NodeName.widget%` tokens. Each token is replaced with the current value of the named widget on the node whose "Node name for S&R" property (or, failing that, title) matches `NodeName` |
| `on_missing` | COMBO | What to do with a token whose **node or widget does not exist**: `Leave as-is` (keep `%...%`, default) / `Empty string` / `Error (stop the job)` |

Output:

| Output | Type | Meaning |
| --- | --- | --- |
| `text` | STRING | The text with all tokens resolved |

### Syntax

```
seed=%KSampler.seed%, cfg=%KSampler.cfg%
```

is replaced with the `seed` / `cfg` widget values of the node whose "Node name for S&R" (or title) is `KSampler`.

> **🆕 Locale-independent references (2026-09)**: switching ComfyUI's display language translates node titles (`Load Image` → `画像を読み込む`), but every node's **"Node name for S&R" property** (right-click → Properties Panel; defaults to the class name such as `LoadImage`) is never translated. Tokens are matched against that property first, and against the title only when no node's S&R name matches — the same order ComfyUI core uses for `Save Image`. Write `%LoadImage.image%` and the token keeps resolving after a language change.

### Date token `%date:format%`

Just like ComfyUI's built-in `Save Image`, you can embed the current date/time.

```
output_%date:yyyy-MM-dd%/%KSampler.seed%
→ output_2026-06-03/12345
```

| Token | Meaning | Example |
| --- | --- | --- |
| `yyyy` / `yy` | Year (4-digit / 2-digit) | `2026` / `26` |
| `MM` / `M` | Month (zero-padded / plain) | `06` / `6` |
| `dd` / `d` | Day (zero-padded / plain) | `03` / `3` |
| `hh` / `h` | Hour (24-hour) | `09` / `9` |
| `mm` / `m` | Minute | `07` / `7` |
| `ss` / `s` | Second | `04` / `4` |

- A bare `%date%` expands as `%date:yyyy-MM-dd%`.
- Any non-token characters (`-`, `_`, `/`, etc.) are kept verbatim.
- The value uses the browser's local time at queue time.

### Modifiers `|modifier`

Smarty-style modifiers post-process a token's value. Separate them with `|`; chained modifiers apply left to right. They work on date tokens too.

```
%LoadImage.image|basename%
→ Cat_photo_01          (when the value is sub/dir/Cat_photo_01.png)

%LoadImage.image|basename|firstword:'_'%
→ Cat
```

| Modifier | Meaning |
| --- | --- |
| `basename` | Strip directory components and the extension from a file path (both `/` and `\` count as separators) |
| `firstword:'_'` | Keep only the first word, using `_` as the separator |
| `firstword:' '` | Keep only the first word, using a space as the separator |
| `firstword` | With no argument, a space **or** an underscore (whichever comes first) ends the word |
| `trim` | Strip leading/trailing whitespace |

- Quote the separator with `'…'` or `"…"`. `\n` / `\r` / `\t` may be written as escape sequences.
- If the separator isn't found in the value, the whole value is returned unchanged.
- An unknown modifier leaves the entire token as `%...%` so you can spot the typo.

### Insert helper (modal)

Instead of typing tokens by hand, click the **"🔍 Insert node value…"** button on the node to open a modal. The button and the modal are shown in Japanese when ComfyUI's language is Japanese, and in English otherwise.

1. Pick a target from the dropdown. It lists a **"📅 Date format"** entry plus each node that has widgets (the node itself is excluded). Nodes are listed by their "Node name for S&R" value; when the title differs it is shown in parentheses, e.g. `LoadImage  (画像を読み込む)`.
2. The list below switches based on your choice:
   - **A node** → that node's widget names and current values.
   - **The date-format entry** → `%date:…%` samples (`yyyy-MM-dd`, `yyyy-MM-dd_hh-mm-ss`, etc.) with live previews.
3. Click a row to select it (double-click inserts immediately and keeps the modal open).
4. Optionally pick a modifier from the **Modifier** dropdown and click **＋ Add** to chain it (the separator field only appears for `firstword`). Added modifiers show up as chips you can remove individually with `✕`, and the preview shows the finished token.
5. Click **Insert** to drop the token at the caret position in `template`.

The date-format entry is always available even when there are no other nodes to reference. The node widget list is only expanded for the one node you pick, so it stays fast even with many nodes in the graph. Works in both Classic and Nodes 2.0 modes.

### How it works & caveats

- **Tokens are resolved in the frontend** (`web/node_value_template.js`) right before the prompt is queued; the resolved string is what reaches the backend, while the `template` widget keeps the original `%...%` text. This is the same mechanism the built-in `Save Image` uses.
- **Lookup order is "Node name for S&R" → title** (same as the built-in `Save Image`). A node whose S&R property equals the name wins; only when no node matches that way is the title (display name when unset) compared. Within each pass, the first node found is used.
- Several nodes of the same class share the same S&R name (e.g. `KSampler`). To tell them apart, rename the property per node in the Properties Panel (e.g. `Sampler_B`) or reference them by title (a title that equals some other node's S&R name loses to that node).
- The insert helper only offers names that are guaranteed to resolve to that node: a second node with a duplicate S&R name is listed by its title only when the title actually reaches it.
- Only **widget values** can be referenced (not output values or metadata).
- The node name and widget name are split on the **first `.`**, so names (S&R or title) containing a `.` are not supported (same limitation as `Save Image`).
- Unresolvable tokens (node or widget not found) are **left as `%...%`** so you can spot typos.
- **`on_missing` changes that**:
  - `Empty string` — a token whose node or widget cannot be found becomes an empty string (modifiers included) — meant for templates that reference nodes you sometimes remove. An unknown modifier on a token that does resolve is still left as `%...%`.
  - `Error (stop the job)` — if any token is unresolvable (node or widget not found, or an unknown modifier), this node raises an error and the job stops; the message lists the offending tokens. The stop happens when this node executes, so nodes that run before it still run.
- If the frontend JS doesn't load, the node passes the `template` through verbatim (tokens left unresolved).

---

## Metadata Viewer-F Node

- Category: `Prompt Palette-F`
- Input: `image` (IMAGE, optional) / outputs: none (display-only node)

A viewer for the metadata embedded in images and videos that works **without running the graph**. Drop a file on the node or pick one with the `📂 Load…` button. Everything is parsed in the browser; the file is not uploaded to the server.

### Checking the metadata of a run's result (`image` input)

🆕 Wire an image into `image` and run the graph: the node shows **the metadata that run embeds in a saved image** (`prompt`, `workflow`, …), so you can check the final result without dropping the saved PNG back in.

- It shows exactly what ComfyUI's own `Save Image` embeds: the run's `prompt` plus `extra_pnginfo` (`workflow`, …) — i.e. the values after Node Value Template and the like have rewritten them at queue time
- An image tensor carries no metadata, so **anything a third-party save node writes on its own** (an A1111-style `parameters` text, …) is not shown. Drop the saved file on the node for that
- For a batch the first image is the thumbnail (the metadata is the same for all); the name field reads `⚡ Run result [1/4]`
- The PNG used for this is written to ComfyUI's `temp` folder; nothing is saved to the output folder
- If ComfyUI runs with `--disable-metadata`, nothing is embedded (same as `Save Image`) and the node says so
- With `image` unwired, the node does nothing when the graph runs (whatever a drop is showing stays)

### Supported formats

| Kind | Format | What is read |
|---|---|---|
| Image | PNG / APNG | `tEXt` / `zTXt` / `iTXt` (`parameters`, `prompt`, `workflow`, …), EXIF |
| Image | JPEG | EXIF (`UserComment`, …), XMP, comments |
| Image | WebP | EXIF (ComfyUI's `prompt:` / `workflow:`), XMP, animation info |
| Image | GIF | Comments, frame count |
| Video | MP4 / MOV | Container metadata (ComfyUI's `prompt` / `workflow`, VHS's `comment`, …), track info |
| Video | WebM / MKV | Tags, track info |

### What it shows

- **Thumbnail and file facts** — format, resolution, file size, frame count, duration, codec. Click the thumbnail to toggle a larger view
  - Animated images (APNG / animated WebP / GIF) get a `▶ Animated` badge with the frame count (the thumbnail itself animates)
  - A video shows its first frame as the thumbnail (there is no playback)
- **Summary** — model, sampling settings (seed / steps / CFG / sampler / scheduler / size / denoise), LoRAs and the positive / negative prompts in a readable form. Understands ComfyUI (`prompt`), A1111 / Forge (`parameters`) and flat JSON such as NovelAI's
- **Embedded metadata** — every entry found, as-is. JSON entries (workflows, …) have three views
  - `Tree` — a collapsible tree. Strings are shown **unescaped** (`\n` → line break, `\"` → `"`). A string that itself contains JSON gets a `{ }` button to expand it
  - `Texts` — only the longer strings (prompts, notes), each with its location in the JSON
  - `Raw` — the formatted JSON

### Copying

- `Copy all` on the summary copies the file facts and the summary as text
- Prompts, LoRAs and every metadata entry have their own `Copy` button
- Hovering a tree row reveals a `⧉` button: **strings are copied as decoded text**, objects / arrays as formatted JSON
- Any text shown can also be selected with the mouse and copied with `Ctrl+C`

### Notes

- Display only: what you load is not saved in the workflow, and the node is empty again after the workflow is reopened
- A file dropped on the node does not trigger ComfyUI's own "load the workflow from this image" (drop it outside the node for that)
- The summary is inferred from the embedded data. For complex workflows some values may be missing or come from the first sampler; check "Embedded metadata" for the exact content
- AVIF / HEIF files are only identified; their metadata is not read
