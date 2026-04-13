<?php
header('Content-Type: application/json');
if (!file_exists(__DIR__ . '/config.php')) { echo json_encode(['error' => 'Run install.php first']); exit; }
require __DIR__ . '/config.php';

function save_upload(array $file, string $dir, string $name): ?string {
    $ext = strtolower(pathinfo($file['name'], PATHINFO_EXTENSION));
    if (!in_array($ext, ['csv'])) return null;
    if ($file['size'] > 10485760) return null;
    $path = $dir . $name . '_' . uniqid() . '.csv';
    return move_uploaded_file($file['tmp_name'], $path) ? $path : null;
}

if (isset($_GET['sample'])) {
    $pos = realpath(__DIR__ . '/../sample_pos.csv');
    $inv = realpath(__DIR__ . '/../sample_invoices.csv');
    if (!$pos || !$inv) { echo json_encode(['error' => 'Sample files not found']); exit; }
    $python = escapeshellarg(PYTHON_PATH);
    $script = escapeshellarg(SCRIPT_PATH);
    $out = shell_exec("$python $script --pos " . escapeshellarg($pos) . " --invoices " . escapeshellarg($inv) . " --format json 2>&1");
    $data = json_decode($out, true);
    echo json_encode($data ?: ['error' => 'Parse error: ' . substr($out, 0, 200)]);
    exit;
}

if ($_SERVER['REQUEST_METHOD'] !== 'POST') { echo json_encode(['error' => 'POST required']); exit; }
if (empty($_FILES['pos']) || empty($_FILES['invoices'])) { echo json_encode(['error' => 'Both files required']); exit; }

$posPath = save_upload($_FILES['pos'], UPLOAD_DIR, 'pos');
$invPath = save_upload($_FILES['invoices'], UPLOAD_DIR, 'inv');

if (!$posPath || !$invPath) { echo json_encode(['error' => 'Could not save uploaded files — CSV only']); exit; }

$threshold = isset($_POST['threshold']) ? (float)$_POST['threshold'] : 5.0;
$currency  = isset($_POST['currency']) && in_array($_POST['currency'], ['GBP','USD','EUR']) ? $_POST['currency'] : 'GBP';

$python = escapeshellarg(PYTHON_PATH);
$script = escapeshellarg(SCRIPT_PATH);
$cmd = "$python $script --pos " . escapeshellarg($posPath) . " --invoices " . escapeshellarg($invPath)
     . " --threshold " . escapeshellarg((string)$threshold)
     . " --currency " . escapeshellarg($currency)
     . " --format json 2>&1";

$out = shell_exec($cmd);
@unlink($posPath);
@unlink($invPath);

$data = json_decode($out, true);
echo json_encode($data ?: ['error' => 'Parse error: ' . substr($out ?? '', 0, 200)]);
