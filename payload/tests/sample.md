---
title: 日本語・ベクター図の変換検証
lang: ja-JP
---

# 変換検証

## 編集可能な文章

日本語の本文です。見出し・本文・表・箇条書きを編集できます。

- 項目一：交通費
- 項目二：資料作成

| 名前 | 状態 |
| --- | --- |
| 日本語 | 確認済み |
| SVG | ベクター保持 |

## PlantUML

```plantuml
@startuml
skinparam defaultFontName Yu Gothic
actor 利用者
participant システム
利用者 -> システム : 日本語の要求
システム --> 利用者 : 応答
@enduml
```

## puml の別名

```puml
@startuml
skinparam defaultFontName Yu Gothic
[入力] --> [出力]
@enduml
```

## Mermaid

```mermaid
flowchart LR
  A[日本語の入力] --> B[文書の出力]
```

## SVGコードブロック

```svg
<svg xmlns="http://www.w3.org/2000/svg" width="360" height="120" viewBox="0 0 360 120"><rect x="1" y="1" width="358" height="118" fill="#e7f1ff" stroke="#235aaa"/><text x="20" y="65" font-family="Yu Gothic" font-size="24">コード内の日本語SVG</text></svg>
```

## SVGの直接記述

<svg xmlns="http://www.w3.org/2000/svg" width="360" height="120" viewBox="0 0 360 120"><circle cx="60" cy="60" r="50" fill="#e7ffe7"/><text x="120" y="65" font-family="Yu Gothic" font-size="24">直接記述の図</text></svg>

## Markdown画像

![外部SVGの参照](sample.svg)

## HTML画像

<img src="sample.svg" alt="HTMLのSVG画像" width="360">
