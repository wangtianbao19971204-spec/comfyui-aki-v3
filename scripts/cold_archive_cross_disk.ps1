<#
Cross-physical-disk cold archival script (Windows PowerShell 5.1 compatible).
Defaults to -Mode Plan (dry-run). In -Mode Apply, verifies distinct physical
DiskIndex via CIM (Win32_LogicalDisk -> Win32_DiskPartition), copies using
robocopy /E /COPY:DAT /XJ, and verifies exact file count, total bytes, and
per-file relative paths and sizes. Source deletion is refused unless
-RemoveSourceAfterVerify is explicitly passed AND every check passes.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][string]$Destination,
    [ValidateSet('Plan','Apply')][string]$Mode = 'Plan',
    [switch]$RemoveSourceAfterVerify,
    [string]$ReceiptPath,
    [int]$Retries = 2,
    [int]$WaitSeconds = 5
)

$ErrorActionPreference = 'Stop'

function Assert-NoReparse([string]$PathValue) {
    $full = [IO.Path]::GetFullPath($PathValue)
    $cursor = $full
    while ($cursor) {
        if (Test-Path -LiteralPath $cursor) {
            $item = Get-Item -LiteralPath $cursor -Force
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                throw "ReparsePoint path is not permitted: $cursor"
            }
        }
        $parent = [IO.Path]::GetDirectoryName($cursor)
        if ($parent -eq $cursor) { break }
        $cursor = $parent
    }
    return $full.TrimEnd('\')
}

function Get-DriveLetter([string]$FullPath) {
    $root = [IO.Path]::GetPathRoot($FullPath)
    if (-not $root -or $root -notmatch '^[A-Za-z]:\\$') {
        throw "Path must reside on a local drive letter: $FullPath"
    }
    return $root.Substring(0, 2).ToUpperInvariant()
}

function Get-PhysicalDiskIndex([string]$DriveLetter) {
    $logicalDisk = Get-CimInstance -ClassName Win32_LogicalDisk -Filter "DeviceID='$DriveLetter'"
    if (-not $logicalDisk) {
        throw "Logical disk not found via CIM: $DriveLetter"
    }
    $partitions = @(Get-CimAssociatedInstance -InputObject $logicalDisk -Association Win32_LogicalDiskToPartition)
    if ($partitions.Count -lt 1) {
        throw "No Win32_DiskPartition associated with $DriveLetter"
    }
    $indexes = @($partitions | ForEach-Object { [int]$_.DiskIndex } | Sort-Object -Unique)
    if ($indexes.Count -ne 1) {
        throw "Expected single physical DiskIndex for $DriveLetter, found: $($indexes -join ',')"
    }
    return $indexes[0]
}

function Get-TreeManifest([string]$RootPath) {
    $files = [Collections.Generic.Dictionary[string, Int64]]::new([StringComparer]::OrdinalIgnoreCase)
    $totalBytes = [Int64]0
    $skippedReparse = 0
    $stack = [Collections.Generic.Stack[string]]::new()
    $stack.Push($RootPath)
    $prefixLen = $RootPath.Length + 1
    while ($stack.Count -gt 0) {
        $dir = $stack.Pop()
        foreach ($entry in (Get-ChildItem -LiteralPath $dir -Force)) {
            if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                $skippedReparse += 1
                continue
            }
            if ($entry.PSIsContainer) {
                $stack.Push($entry.FullName)
            } else {
                $rel = $entry.FullName.Substring($prefixLen)
                $len = [Int64]$entry.Length
                $files[$rel] = $len
                $totalBytes += $len
            }
        }
    }
    return [ordered]@{
        files = $files
        count = $files.Count
        bytes = $totalBytes
        skipped_reparse = $skippedReparse
    }
}

function Write-Utf8NoBom([string]$PathValue, [string]$Text) {
    $dir = Split-Path -Parent $PathValue
    if ($dir -and -not (Test-Path -LiteralPath $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
    $encoding = [Text.UTF8Encoding]::new($false)
    [IO.File]::WriteAllText($PathValue, $Text, $encoding)
}

function Remove-VerifiedSource([string]$RootPath, $ExpectedManifest) {
    $stack = [Collections.Generic.Stack[string]]::new()
    $dirs = [Collections.Generic.List[string]]::new()
    $stack.Push($RootPath)
    while ($stack.Count -gt 0) {
        $dir = $stack.Pop()
        $dirs.Add($dir)
        foreach ($entry in (Get-ChildItem -LiteralPath $dir -Force)) {
            if ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) {
                continue
            }
            if ($entry.PSIsContainer) {
                $stack.Push($entry.FullName)
            } else {
                $rel = $entry.FullName.Substring($RootPath.Length + 1)
                if (-not $ExpectedManifest.files.ContainsKey($rel)) {
                    throw "Refusing to delete unexpected file not in verified manifest: $rel"
                }
                if ([Int64]$entry.Length -ne $ExpectedManifest.files[$rel]) {
                    throw "Refusing to delete modified file: $rel"
                }
                Remove-Item -LiteralPath $entry.FullName -Force
            }
        }
    }
    $dirs | Sort-Object { $_.Length } -Descending | ForEach-Object {
        $remaining = @(Get-ChildItem -LiteralPath $_ -Force)
        if ($remaining.Count -eq 0) {
            Remove-Item -LiteralPath $_ -Force
        }
    }
}

$sourceFull = Assert-NoReparse $Source
$destFull = Assert-NoReparse $Destination
if (-not (Test-Path -LiteralPath $sourceFull -PathType Container)) {
    throw "Source directory does not exist: $sourceFull"
}
if ($sourceFull + '\' -eq [IO.Path]::GetPathRoot($sourceFull)) {
    throw "Broad drive-root source is forbidden: $sourceFull"
}
if ($destFull + '\' -eq [IO.Path]::GetPathRoot($destFull)) {
    throw "Broad drive-root destination is forbidden: $destFull"
}
if ($destFull -eq $sourceFull -or $destFull.StartsWith($sourceFull + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw "Destination must not equal or reside inside source."
}
if ($sourceFull.StartsWith($destFull + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw "Source must not reside inside destination."
}

$srcDrive = Get-DriveLetter $sourceFull
$dstDrive = Get-DriveLetter $destFull
$srcDiskIndex = Get-PhysicalDiskIndex $srcDrive
$dstDiskIndex = Get-PhysicalDiskIndex $dstDrive
if ($srcDiskIndex -eq $dstDiskIndex) {
    throw "Cross-physical-disk check failed: $srcDrive and $dstDrive share DiskIndex $srcDiskIndex"
}

$srcBefore = Get-TreeManifest $sourceFull
$robocopyArgs = @($sourceFull, $destFull, '/E', '/COPY:DAT', '/XJ', "/R:$Retries", "/W:$WaitSeconds", '/NP', '/NDL', '/NFL')

if (-not $ReceiptPath) {
    $ReceiptPath = $destFull + '.archive_receipt.json'
}
$receiptFull = Assert-NoReparse $ReceiptPath

if ($Mode -eq 'Plan') {
    $plan = [ordered]@{
        schema = 1
        mode = 'Plan'
        checked_at = [DateTimeOffset]::UtcNow.ToString('o')
        source = $sourceFull
        destination = $destFull
        source_drive = $srcDrive
        source_disk_index = $srcDiskIndex
        destination_drive = $dstDrive
        destination_disk_index = $dstDiskIndex
        cross_physical_disk = $true
        source_files = $srcBefore.count
        source_bytes = $srcBefore.bytes
        source_skipped_reparse = $srcBefore.skipped_reparse
        robocopy_command = 'robocopy ' + ($robocopyArgs -join ' ')
        remove_source_after_verify = [bool]$RemoveSourceAfterVerify
        receipt_path = $receiptFull
    }
    $plan | ConvertTo-Json -Depth 6
    exit 0
}

$dstLogical = Get-CimInstance -ClassName Win32_LogicalDisk -Filter "DeviceID='$dstDrive'"
if ([Int64]$dstLogical.FreeSpace -lt $srcBefore.bytes) {
    throw "Insufficient destination free space on $dstDrive."
}

New-Item -ItemType Directory -Path $destFull -Force | Out-Null
& robocopy.exe @robocopyArgs | Out-Null
$robocopyExit = $LASTEXITCODE
if ($robocopyExit -ge 8) {
    throw "robocopy failed with exit code $robocopyExit"
}

$srcAfter = Get-TreeManifest $sourceFull
$dstAfter = Get-TreeManifest $destFull

$missingFiles = [Collections.Generic.List[string]]::new()
$sizeMismatches = [Collections.Generic.List[string]]::new()
$sourceChanged = ($srcAfter.count -ne $srcBefore.count) -or ($srcAfter.bytes -ne $srcBefore.bytes)
foreach ($kvp in $srcBefore.files.GetEnumerator()) {
    if (-not $srcAfter.files.ContainsKey($kvp.Key) -or $srcAfter.files[$kvp.Key] -ne $kvp.Value) {
        $sourceChanged = $true
    }
    if (-not $dstAfter.files.ContainsKey($kvp.Key)) {
        $missingFiles.Add($kvp.Key)
    } elseif ($dstAfter.files[$kvp.Key] -ne $kvp.Value) {
        $sizeMismatches.Add($kvp.Key)
    }
}

$countsMatch = ($srcBefore.count -eq $dstAfter.count) -and ($srcBefore.bytes -eq $dstAfter.bytes)
$verified = $countsMatch -and ($missingFiles.Count -eq 0) -and ($sizeMismatches.Count -eq 0) -and (-not $sourceChanged)

$sourceRemoved = $false
if ($RemoveSourceAfterVerify) {
    if (-not $verified) {
        throw "Verification failed; refusing to remove source."
    }
    Remove-VerifiedSource $sourceFull $srcBefore
    $sourceRemoved = $true
}

$receipt = [ordered]@{
    schema = 1
    mode = 'Apply'
    completed_at = [DateTimeOffset]::UtcNow.ToString('o')
    source = $sourceFull
    destination = $destFull
    source_drive = $srcDrive
    source_disk_index = $srcDiskIndex
    destination_drive = $dstDrive
    destination_disk_index = $dstDiskIndex
    cross_physical_disk = $true
    robocopy_exit_code = $robocopyExit
    source_files = $srcBefore.count
    source_bytes = $srcBefore.bytes
    source_skipped_reparse = $srcBefore.skipped_reparse
    destination_files = $dstAfter.count
    destination_bytes = $dstAfter.bytes
    source_changed_during_copy = $sourceChanged
    missing_count = $missingFiles.Count
    size_mismatch_count = $sizeMismatches.Count
    verified = $verified
    remove_source_requested = [bool]$RemoveSourceAfterVerify
    source_removed = $sourceRemoved
}
$receiptJson = ($receipt | ConvertTo-Json -Depth 6) + "`n"
Write-Utf8NoBom $receiptFull $receiptJson
$receiptJson
if (-not $verified) {
    exit 1
}
