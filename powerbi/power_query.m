let
    Source = Parquet.Document(File.Contents(ProjectRoot & "/data/processed/daily.parquet")),
    Typed = Table.TransformColumnTypes(Source,{{"date", type date},{"vehicle", Int64.Type},{"energy", type number},{"km", type number}}),
    Validated = Table.SelectRows(Typed, each [km] >= 0 and [soh] >= 0 and [soh] <= 100)
in
    Validated
