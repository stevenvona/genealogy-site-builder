<?php
header('Content-Type: application/json; charset=UTF-8');
header('X-Content-Type-Options: nosniff');
header('X-Robots-Tag: noindex, nofollow, noarchive');

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    http_response_code(405);
    echo json_encode(['ok' => false, 'error' => 'Method not allowed']);
    exit;
}

require __DIR__ . '/config.php';

function fail($code, $msg) {
    http_response_code($code);
    echo json_encode(['ok' => false, 'error' => $msg]);
    exit;
}

// Honeypot anti-spam field — silently pretend success if filled
if (!empty($_POST['website_url'] ?? '')) {
    echo json_encode(['ok' => true, 'id' => 'ok']);
    exit;
}

// Ensure locked queue directories exist
$pendingDir = $SUBMISSIONS_DIR . '/pending';
$rateDir = $SUBMISSIONS_DIR . '/.ratelimit';
foreach ([$SUBMISSIONS_DIR, $pendingDir, $rateDir] as $d) {
    if (!is_dir($d) && !mkdir($d, 0750, true) && !is_dir($d)) {
        fail(500, 'Could not prepare submission storage.');
    }
}

// Per-IP file-based rate limit: max 10 submissions per hour
$ip = $_SERVER['REMOTE_ADDR'] ?? 'unknown';
$ipHash = hash('sha256', $ADMIN_SALT . ':' . $ip);
$rateFile = $rateDir . '/' . substr($ipHash, 0, 24) . '.json';
$now = time();
$window = 3600;
$hits = [];
if (is_file($rateFile)) {
    $raw = json_decode(@file_get_contents($rateFile), true);
    if (is_array($raw)) {
        foreach ($raw as $ts) {
            if (is_int($ts) && ($now - $ts) < $window) {
                $hits[] = $ts;
            }
        }
    }
}
if (count($hits) >= 10) {
    fail(429, 'Too many submissions from this connection — please try again in an hour.');
}

// Validate text fields
$allowedCategories = [
    'Correction / Dates',
    'Photo Upload',
    'New Family Member',
    'Story / Address / Burial',
    'Other'
];
$submitterName = trim((string)($_POST['submitter_name'] ?? ''));
$contact = trim((string)($_POST['contact'] ?? ''));
$category = trim((string)($_POST['category'] ?? 'Correction / Dates'));
$personId = trim((string)($_POST['person_id'] ?? ''));
$personName = trim((string)($_POST['person_name'] ?? ''));
$details = trim((string)($_POST['details'] ?? ''));

if ($submitterName === '' || strlen($submitterName) > 120) {
    fail(400, 'Please enter your name (up to 120 characters).');
}
if (strlen($contact) > 160) {
    fail(400, 'Contact info is too long (max 160 characters).');
}
if (!in_array($category, $allowedCategories, true)) {
    $category = 'Other';
}
if ($personId !== '' && !preg_match('/^[A-Za-z0-9_-]{1,64}$/', $personId)) {
    fail(400, 'Invalid person identifier.');
}
if (strlen($personName) > 160) {
    fail(400, 'Person name is too long.');
}
if (strlen($details) > 5000) {
    fail(400, 'Details are too long (max 5,000 characters).');
}

// Validate optional photo upload
$hasPhoto = isset($_FILES['photo']) && $_FILES['photo']['error'] !== UPLOAD_ERR_NO_FILE;
$photoFile = '';
$photoMime = '';
$subId = gmdate('Ymd_His') . '_' . bin2hex(random_bytes(4));

if ($hasPhoto) {
    $f = $_FILES['photo'];
    if ($f['error'] !== UPLOAD_ERR_OK) {
        fail(400, 'Photo upload failed — please try a smaller image.');
    }
    if ($f['size'] > 8 * 1024 * 1024) {
        fail(400, 'Photo must be 8 MB or smaller.');
    }
    $info = @getimagesize($f['tmp_name']);
    if ($info === false) {
        fail(400, 'Uploaded file must be a valid JPG, PNG, or WebP image.');
    }
    $mimeMap = [
        IMAGETYPE_JPEG => ['ext' => 'jpg',  'mime' => 'image/jpeg'],
        IMAGETYPE_PNG  => ['ext' => 'png',  'mime' => 'image/png'],
        IMAGETYPE_WEBP => ['ext' => 'webp', 'mime' => 'image/webp'],
    ];
    if (!isset($mimeMap[$info[2]])) {
        fail(400, 'Only JPG, PNG, and WebP photos are allowed.');
    }
    $photoFile = $subId . '.' . $mimeMap[$info[2]]['ext'];
    $photoMime = $mimeMap[$info[2]]['mime'];
    $destPath = $pendingDir . '/' . $photoFile;
    if (!move_uploaded_file($f['tmp_name'], $destPath)) {
        fail(500, 'Could not save uploaded photo.');
    }
    @chmod($destPath, 0640);
}

if ($details === '' && !$hasPhoto) {
    fail(400, 'Please include either a note/update or attach a photo.');
}

$record = [
    'id' => $subId,
    'created_at' => gmdate('c'),
    'status' => 'pending',
    'person_id' => $personId,
    'person_name' => $personName,
    'category' => $category,
    'submitter_name' => $submitterName,
    'contact' => $contact,
    'details' => $details,
    'photo_file' => $photoFile,
    'photo_mime' => $photoMime,
    'ip_hash' => substr($ipHash, 0, 16)
];

$jsonPath = $pendingDir . '/' . $subId . '.json';
if (file_put_contents($jsonPath, json_encode($record, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE)) === false) {
    if ($photoFile && is_file($pendingDir . '/' . $photoFile)) {
        @unlink($pendingDir . '/' . $photoFile);
    }
    fail(500, 'Could not save submission.');
}
@chmod($jsonPath, 0640);

$hits[] = $now;
@file_put_contents($rateFile, json_encode($hits));

echo json_encode(['ok' => true, 'id' => $subId]);
