<?php
header('X-Content-Type-Options: nosniff');
header('X-Robots-Tag: noindex, nofollow, noarchive');

if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    header('Content-Type: application/json; charset=UTF-8');
    http_response_code(405);
    echo json_encode(['ok' => false, 'error' => 'Method not allowed']);
    exit;
}

require __DIR__ . '/config.php';

function fail($code, $msg) {
    header('Content-Type: application/json; charset=UTF-8');
    http_response_code($code);
    echo json_encode(['ok' => false, 'error' => $msg]);
    exit;
}

function publish_portrait($srcPath, $personId, $photosDir) {
    if (!preg_match('/^[A-Za-z0-9_-]{1,64}$/', $personId)) {
        return ['ok' => false, 'error' => 'Invalid person ID.'];
    }
    $info = @getimagesize($srcPath);
    if ($info === false) {
        return ['ok' => false, 'error' => 'Invalid image file.'];
    }
    $type = $info[2];
    $extMap = [IMAGETYPE_JPEG => 'jpg', IMAGETYPE_PNG => 'png', IMAGETYPE_WEBP => 'webp'];
    if (!isset($extMap[$type])) {
        return ['ok' => false, 'error' => 'Only JPG, PNG, and WebP images are supported.'];
    }
    if (!is_dir($photosDir) && !@mkdir($photosDir, 0755, true) && !is_dir($photosDir)) {
        return ['ok' => false, 'error' => 'Could not create photos directory.'];
    }

    $w = (int)$info[0];
    $h = (int)$info[1];
    $photoRel = '';
    $thumbRel = '';

    $canGd = function_exists('imagecreatetruecolor') && function_exists('imagejpeg');
    $srcImg = null;
    if ($canGd) {
        if ($type === IMAGETYPE_JPEG && function_exists('imagecreatefromjpeg')) {
            $srcImg = @imagecreatefromjpeg($srcPath);
            if ($srcImg && function_exists('exif_read_data') && function_exists('imagerotate')) {
                $exif = @exif_read_data($srcPath);
                $ori = (int)($exif['Orientation'] ?? 1);
                if ($ori === 3) { $srcImg = imagerotate($srcImg, 180, 0); }
                elseif ($ori === 6) { $srcImg = imagerotate($srcImg, -90, 0); }
                elseif ($ori === 8) { $srcImg = imagerotate($srcImg, 90, 0); }
            }
        } elseif ($type === IMAGETYPE_PNG && function_exists('imagecreatefrompng')) {
            $srcImg = @imagecreatefrompng($srcPath);
        } elseif ($type === IMAGETYPE_WEBP && function_exists('imagecreatefromwebp')) {
            $srcImg = @imagecreatefromwebp($srcPath);
        }
    }

    if ($srcImg) {
        $sw = imagesx($srcImg);
        $sh = imagesy($srcImg);

        // Full portrait (max 1200px side, re-encoded JPEG strips all EXIF/GPS metadata)
        $maxSide = 1200;
        $scale = min(1.0, $maxSide / max(1, max($sw, $sh)));
        $fw = max(1, (int)round($sw * $scale));
        $fh = max(1, (int)round($sh * $scale));
        $fullCanvas = imagecreatetruecolor($fw, $fh);
        $white = imagecolorallocate($fullCanvas, 255, 255, 255);
        imagefill($fullCanvas, 0, 0, $white);
        imagecopyresampled($fullCanvas, $srcImg, 0, 0, 0, 0, $fw, $fh, $sw, $sh);
        $fullDst = $photosDir . '/' . $personId . '.jpg';
        if (!@imagejpeg($fullCanvas, $fullDst, 85)) {
            imagedestroy($fullCanvas);
            imagedestroy($srcImg);
            return ['ok' => false, 'error' => 'Could not write portrait JPEG.'];
        }
        imagedestroy($fullCanvas);
        @chmod($fullDst, 0644);

        // Face-friendly 240x240 square crop (upper-center y=0.25)
        $side = min($sw, $sh);
        $sx = (int)round(($sw - $side) * 0.5);
        $sy = (int)round(($sh - $side) * 0.25);
        $thumbCanvas = imagecreatetruecolor(240, 240);
        $white2 = imagecolorallocate($thumbCanvas, 255, 255, 255);
        imagefill($thumbCanvas, 0, 0, $white2);
        imagecopyresampled($thumbCanvas, $srcImg, 0, 0, $sx, $sy, 240, 240, $side, $side);
        $thumbDst = $photosDir . '/' . $personId . '_thumb.jpg';
        if (!@imagejpeg($thumbCanvas, $thumbDst, 82)) {
            imagedestroy($thumbCanvas);
            imagedestroy($srcImg);
            return ['ok' => false, 'error' => 'Could not write thumbnail JPEG.'];
        }
        imagedestroy($thumbCanvas);
        @chmod($thumbDst, 0644);
        imagedestroy($srcImg);

        $photoRel = 'photos/' . $personId . '.jpg';
        $thumbRel = 'photos/' . $personId . '_thumb.jpg';
    } else {
        // Fallback when GD is unavailable
        $ext = $extMap[$type];
        $dst = $photosDir . '/' . $personId . '.' . $ext;
        if (!@copy($srcPath, $dst)) {
            return ['ok' => false, 'error' => 'Could not save portrait file.'];
        }
        @chmod($dst, 0644);
        $photoRel = 'photos/' . $personId . '.' . $ext;
        $thumbRel = $photoRel;
    }

    $ver = time();
    $manifestPath = $photosDir . '/live_manifest.json';
    $fp = @fopen($manifestPath, 'c+');
    if ($fp) {
        flock($fp, LOCK_EX);
        $raw = stream_get_contents($fp);
        $manifest = json_decode($raw ?: '{}', true);
        if (!is_array($manifest)) {
            $manifest = [];
        }
        $manifest[$personId] = [
            'photo' => $photoRel,
            'photo_thumb' => $thumbRel,
            'v' => $ver
        ];
        ftruncate($fp, 0);
        rewind($fp);
        fwrite($fp, json_encode($manifest, JSON_PRETTY_PRINT | JSON_UNESCAPED_SLASHES));
        fflush($fp);
        flock($fp, LOCK_UN);
        fclose($fp);
        @chmod($manifestPath, 0644);
    } else {
        return ['ok' => false, 'error' => 'Could not update live_manifest.json.'];
    }

    return ['ok' => true, 'person_id' => $personId, 'photo' => $photoRel, 'photo_thumb' => $thumbRel, 'v' => $ver];
}

$pass = trim((string)($_SERVER['HTTP_X_ADMIN_PASS'] ?? $_POST['pass'] ?? ''));
if ($pass === '' || !hash_equals($ADMIN_HASH, hash('sha256', $ADMIN_SALT . ':' . $pass))) {
    fail(401, 'Unauthorized');
}

$buckets = ['pending', 'approved', 'rejected'];
foreach ($buckets as $b) {
    $d = $SUBMISSIONS_DIR . '/' . $b;
    if (!is_dir($d)) {
        @mkdir($d, 0750, true);
    }
}

$action = (string)($_POST['action'] ?? 'list');

if ($action === 'list') {
    header('Content-Type: application/json; charset=UTF-8');
    $out = ['ok' => true];
    foreach ($buckets as $b) {
        $items = [];
        $files = glob($SUBMISSIONS_DIR . '/' . $b . '/*.json') ?: [];
        foreach ($files as $fp) {
            $data = json_decode(@file_get_contents($fp), true);
            if (is_array($data)) {
                $data['status'] = $b;
                $items[] = $data;
            }
        }
        usort($items, function($a, $b) {
            return strcmp($b['created_at'] ?? '', $a['created_at'] ?? '');
        });
        $out[$b] = $items;
    }
    echo json_encode($out, JSON_UNESCAPED_UNICODE);
    exit;
}

if ($action === 'upload_portrait') {
    header('Content-Type: application/json; charset=UTF-8');
    $personId = trim((string)($_POST['person_id'] ?? ''));
    if ($personId === '' || !preg_match('/^[A-Za-z0-9_-]{1,64}$/', $personId)) {
        fail(400, 'Please choose a valid family member.');
    }
    if (!isset($_FILES['photo']) || $_FILES['photo']['error'] !== UPLOAD_ERR_OK) {
        fail(400, 'Please choose a valid photo (JPG, PNG, or WebP up to 8 MB).');
    }
    $f = $_FILES['photo'];
    if ($f['size'] > 8 * 1024 * 1024) {
        fail(400, 'Photo must be 8 MB or smaller.');
    }
    $res = publish_portrait($f['tmp_name'], $personId, dirname(__DIR__) . '/photos');
    if (!$res['ok']) {
        fail(400, $res['error'] ?? 'Could not publish portrait.');
    }
    echo json_encode($res, JSON_UNESCAPED_SLASHES);
    exit;
}

$id = (string)($_POST['id'] ?? '');
$bucket = (string)($_POST['bucket'] ?? 'pending');
if (!preg_match('/^[0-9]{8}_[0-9]{6}_[a-f0-9]{8}$/', $id)) {
    fail(400, 'Invalid submission ID.');
}
if (!in_array($bucket, $buckets, true)) {
    fail(400, 'Invalid bucket.');
}

$srcJson = $SUBMISSIONS_DIR . '/' . $bucket . '/' . $id . '.json';
if (!is_file($srcJson)) {
    fail(404, 'Submission not found.');
}
$meta = json_decode(@file_get_contents($srcJson), true);
if (!is_array($meta)) {
    fail(500, 'Corrupt submission record.');
}

if ($action === 'photo') {
    $pf = (string)($meta['photo_file'] ?? '');
    if ($pf === '' || !preg_match('/^[0-9]{8}_[0-9]{6}_[a-f0-9]{8}\.(jpg|png|webp)$/', $pf)) {
        fail(404, 'No photo attached.');
    }
    $path = $SUBMISSIONS_DIR . '/' . $bucket . '/' . $pf;
    if (!is_file($path)) {
        fail(404, 'Photo file missing.');
    }
    $mime = $meta['photo_mime'] ?? 'application/octet-stream';
    if (!in_array($mime, ['image/jpeg', 'image/png', 'image/webp'], true)) {
        $mime = 'application/octet-stream';
    }
    header('Content-Type: ' . $mime);
    header('Content-Length: ' . filesize($path));
    header('Cache-Control: no-store');
    readfile($path);
    exit;
}

$targetMap = ['approve' => 'approved', 'reject' => 'rejected', 'restore' => 'pending'];
if (!isset($targetMap[$action])) {
    fail(400, 'Unknown action.');
}
$target = $targetMap[$action];

$photoPublished = !empty($meta['photo_published']);
$pf = (string)($meta['photo_file'] ?? '');
$overridePid = trim((string)($_POST['person_id'] ?? ''));
if ($overridePid !== '' && !preg_match('/^[A-Za-z0-9_-]{1,64}$/', $overridePid)) {
    fail(400, 'Invalid person ID.');
}
$overrideName = trim((string)($_POST['person_name'] ?? ''));
$targetPid = $overridePid !== '' ? $overridePid : trim((string)($meta['person_id'] ?? ''));
$publishPhoto = (string)($_POST['publish_photo'] ?? '1') === '1';

if ($target === $bucket) {
    header('Content-Type: application/json; charset=UTF-8');
    echo json_encode(['ok' => true, 'status' => $target, 'photo_published' => $photoPublished]);
    exit;
}

$meta['status'] = $target;
$meta['reviewed_at'] = gmdate('c');
$dstJson = $SUBMISSIONS_DIR . '/' . $target . '/' . $id . '.json';
$finalPhotoPath = '';

if ($pf !== '' && preg_match('/^[0-9]{8}_[0-9]{6}_[a-f0-9]{8}\.(jpg|png|webp)$/', $pf)) {
    $srcPhoto = $SUBMISSIONS_DIR . '/' . $bucket . '/' . $pf;
    $dstPhoto = $SUBMISSIONS_DIR . '/' . $target . '/' . $pf;
    if (is_file($srcPhoto)) {
        @rename($srcPhoto, $dstPhoto);
        $finalPhotoPath = is_file($dstPhoto) ? $dstPhoto : $srcPhoto;
    } elseif (is_file($dstPhoto)) {
        $finalPhotoPath = $dstPhoto;
    }
}

$pubError = '';
if ($action === 'approve' && $publishPhoto && $finalPhotoPath !== '' && $targetPid !== '') {
    $pubRes = publish_portrait($finalPhotoPath, $targetPid, dirname(__DIR__) . '/photos');
    if ($pubRes['ok']) {
        $photoPublished = true;
        $meta['photo_published'] = true;
        $meta['person_id'] = $targetPid;
        if ($overrideName !== '') {
            $meta['person_name'] = substr($overrideName, 0, 160);
        }
    } else {
        $pubError = $pubRes['error'] ?? 'Could not publish photo.';
    }
}

file_put_contents($dstJson, json_encode($meta, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE));
@chmod($dstJson, 0640);
@unlink($srcJson);

header('Content-Type: application/json; charset=UTF-8');
echo json_encode([
    'ok' => true,
    'status' => $target,
    'photo_published' => $photoPublished,
    'publish_error' => $pubError
], JSON_UNESCAPED_SLASHES);
