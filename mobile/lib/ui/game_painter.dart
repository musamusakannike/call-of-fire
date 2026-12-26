import 'dart:math' as math;
import 'dart:ui' as ui;
import 'package:flutter/material.dart';

import '../game/asset_cache.dart';
import '../game/engine.dart';
import '../game/models.dart';

/// Hardware-accelerated CustomPainter rendering the grass-yard house compound,
/// connected walls, glass windows, shiftable furniture, actors, effects, and minimap.
class GameWorldPainter extends CustomPainter {
  final GameEngine engine;
  final GameAssetCache assets;

  GameWorldPainter(this.engine, this.assets);

  @override
  void paint(Canvas canvas, Size size) {
    canvas.drawRect(Offset.zero & size, Paint()..color = const Color(0xFF0E141C));
    if (!engine.ready) return;

    final zoom = (size.height / 540.0).clamp(0.75, 1.35);
    final ox = size.width * 0.5 - engine.camX * zoom + engine.shakeX;
    final oy = size.height * 0.5 - engine.camY * zoom + engine.shakeY;

    canvas.save();
    canvas.translate(ox, oy);
    canvas.scale(zoom);

    // Visible tile bounds
    final minC = math.max(0, ((-ox / zoom) / kTileSize).floor() - 1);
    final maxC = math.min(engine.cols - 1, (((size.width - ox) / zoom) / kTileSize).ceil() + 1);
    final minR = math.max(0, ((-oy / zoom) / kTileSize).floor() - 1);
    final maxR = math.min(engine.rows - 1, (((size.height - oy) / zoom) / kTileSize).ceil() + 1);

    final imgPaint = Paint()..filterQuality = FilterQuality.low;

    // 1. Multi-terrain floors & glass windows
    final trimColor = switch (engine.theme) {
      'lab' => const Color(0xFF73A5BE),
      'outpost' => const Color(0xFFBA7E44),
      'foundry' => const Color(0xFFD75C24),
      _ => const Color(0xFFE26C1E),
    };
    final wallTop = const Color(0xFF42474E);

    for (int r = minR; r <= maxR; r++) {
      for (int c = minC; c <= maxC; c++) {
        final ch = engine.grid[r][c];
        final dst = Rect.fromLTWH(c * kTileSize, r * kTileSize, kTileSize, kTileSize);
        if (ch == '#') continue;
        final h = (r * 31 + c * 17) & 0xFF;
        final key = switch (ch) {
          'G' => const ['floor_grass', 'floor_grass_alt', 'floor_grass_3', 'floor_grass_4'][h % 4],
          'D' => (h % 2 == 0) ? 'floor_dirt' : 'floor_dirt_alt',
          '=' => const ['floor_wood', 'floor_wood_alt', 'floor_wood_3'][h % 3],
          'T' => (h % 2 == 0) ? 'floor_checker' : 'floor_checker_alt',
          'C' => (h % 2 == 0) ? 'floor_terracotta' : 'floor_terracotta_alt',
          'R' => (h % 2 == 0) ? 'floor_road' : 'floor_road_alt',
          'L' => 'floor_lab',
          'W' => 'floor_water',
          '|' || '-' => 'floor_wood',
          _ => 'floor_wood',
        };
        _drawTile(canvas, 'assets/tiles/$key.png', dst, imgPaint);
        if (ch == '|' || ch == '-') {
          _drawTile(canvas, ch == '|' ? 'assets/tiles/window_v.png' : 'assets/tiles/window_h.png', dst, imgPaint);
        }
      }
    }

    // 2. Seamless connected architectural walls + drop shadows
    final wallPaint = Paint()..color = wallTop;
    final trimPaint = Paint()..color = trimColor;
    final shadowPaint = Paint()..color = const Color(0x3E000000);
    const trimW = 8.0;

    for (int r = minR; r <= maxR; r++) {
      for (int c = minC; c <= maxC; c++) {
        if (engine.grid[r][c] != '#') continue;
        final x = c * kTileSize;
        final y = r * kTileSize;
        final nW = r > 0 ? engine.isOpaqueTile(c, r - 1) : true;
        final sW = r < engine.rows - 1 ? engine.isOpaqueTile(c, r + 1) : true;
        final wW = c > 0 ? engine.isOpaqueTile(c - 1, r) : true;
        final eW = c < engine.cols - 1 ? engine.isOpaqueTile(c + 1, r) : true;

        canvas.drawRect(Rect.fromLTWH(x, y, kTileSize, kTileSize), wallPaint);
        if (!nW) canvas.drawRect(Rect.fromLTWH(x, y, kTileSize, trimW), trimPaint);
        if (!sW) {
          canvas.drawRect(Rect.fromLTWH(x, y + kTileSize - trimW, kTileSize, trimW), trimPaint);
          canvas.drawRect(Rect.fromLTWH(x, y + kTileSize, kTileSize, 10), shadowPaint);
        }
        if (!wW) canvas.drawRect(Rect.fromLTWH(x, y, trimW, kTileSize), trimPaint);
        if (!eW) {
          canvas.drawRect(Rect.fromLTWH(x + kTileSize - trimW, y, trimW, kTileSize), trimPaint);
          canvas.drawRect(Rect.fromLTWH(x + kTileSize, y, 8, kTileSize), shadowPaint);
        }
      }
    }

    // 3. Ground decor (rugs & outdoor debris)
    for (final dec in engine.decorData) {
      final tk = (dec['tile'] ?? 'rug_orange') as String;
      final sz = ((dec['size'] ?? kTileSize) as num).toDouble();
      final wx = ((dec['col'] as num).toDouble() + 0.5) * kTileSize;
      final wy = ((dec['row'] as num).toDouble() + 0.5) * kTileSize;
      final ang = ((dec['angle'] ?? 0) as num).toDouble() * math.pi / 180.0;
      _drawRotatedTile(canvas, 'assets/tiles/$tk.png', wx, wy, sz, ang, imgPaint);
    }

    // 4. Goal zone & decals
    if (engine.goalZone != null) {
      final gz = engine.goalZone!;
      canvas.drawCircle(
        Offset(gz[0], gz[1]),
        gz[2],
        Paint()
          ..color = const Color(0xFF3ED68C)
          ..style = PaintingStyle.stroke
          ..strokeWidth = 3,
      );
    }
    for (final d in engine.decals) {
      canvas.drawCircle(Offset(d.x, d.y), d.radius, Paint()..color = d.color.withValues(alpha: 0.7));
    }

    // 5. Gas leak hazard zones
    for (final g in engine.gasZones) {
      canvas.drawCircle(Offset(g.x, g.y), g.radius, Paint()..color = const Color(0x4846E16E));
      canvas.drawCircle(
        Offset(g.x, g.y),
        g.radius,
        Paint()
          ..color = const Color(0xCC78FF8C)
          ..style = PaintingStyle.stroke
          ..strokeWidth = 3,
      );
    }

    // 6. Props (shiftable furniture, crates, barrels, counters, doors, switches, traps)
    for (final pr in engine.props) {
      if (!pr.alive || pr.kind == 'bush' || pr.kind == 'bush_small') continue;
      if (pr.kind == 'door' && pr.isOpen) continue;
      if (pr.kind == 'switch') {
        canvas.drawRRect(
          RRect.fromRectAndRadius(Rect.fromCenter(center: Offset(pr.x, pr.y), width: pr.w, height: pr.h), const Radius.circular(6)),
          Paint()..color = pr.pressed ? const Color(0xFF3ED68C) : const Color(0xFFFF8A2A),
        );
        continue;
      }
      if (pr.kind == 'trap') {
        canvas.drawCircle(
          Offset(pr.x, pr.y),
          14,
          Paint()
            ..color = pr.cooldown <= 0 ? const Color(0xFFDC4B32) : const Color(0xFF5A5A60)
            ..style = PaintingStyle.stroke
            ..strokeWidth = 3,
        );
        continue;
      }
      final sz = math.max(pr.w, pr.h);
      canvas.drawCircle(Offset(pr.x + 3, pr.y + 4), sz * 0.4, Paint()..color = const Color(0x36000000));
      final tk = pr.kind == 'door'
          ? (pr.orientation == 'h' ? 'door_energy_h' : 'door_energy_v')
          : pr.tileKey;
      _drawRotatedTile(canvas, 'assets/tiles/$tk.png', pr.x, pr.y, sz, pr.angle * math.pi / 180.0, imgPaint);
    }

    // 7. Pickups
    for (final pk in engine.pickups) {
      final py = pk.y + math.sin(pk.bob) * 3.0;
      final col = switch (pk.kind) {
        'medkit' => const Color(0xFF3ED68C),
        'ammo' => const Color(0xFFFFBA49),
        'grenade' => const Color(0xFFFF6E3C),
        'overclock' => const Color(0xFF38C8F5),
        _ => Colors.white,
      };
      canvas.drawCircle(Offset(pk.x, py), 13, Paint()..color = const Color(0xFF12161E));
      canvas.drawCircle(Offset(pk.x, py), 10, Paint()..color = col);
    }

    // 8. Actors
    for (final a in engine.actors) {
      if (!a.alive) continue;
      final sc = a.isBoss ? 1.35 : 1.0;
      final pose = a.reloadTimer > 0 ? 'reload' : a.currentWeapon.pose;
      final p = Paint()..filterQuality = FilterQuality.low;
      if (a.isEcho) p.color = Colors.white.withValues(alpha: 0.55);
      _drawRotatedSprite(
        canvas,
        'assets/sprites/${a.charSprite}_$pose.png',
        a.x,
        a.y,
        sc,
        a.angleDeg * math.pi / 180.0,
        p,
      );
      if (a.isEcho) {
        canvas.drawCircle(
          Offset(a.x, a.y),
          22 * sc,
          Paint()
            ..color = a.corruptedEcho ? const Color(0xFFFF4178) : const Color(0xFF38C8F5)
            ..style = PaintingStyle.stroke
            ..strokeWidth = 2,
        );
      } else if (a.overclockActive) {
        canvas.drawCircle(
          Offset(a.x, a.y),
          26 * sc,
          Paint()
            ..color = const Color(0xFF38C8F5)
            ..style = PaintingStyle.stroke
            ..strokeWidth = 2.5,
        );
      }
      if (a.muzzleFlash > 0) {
        final rad = a.angleDeg * math.pi / 180.0;
        _drawRotatedTile(
          canvas,
          'assets/sprites/muzzle.png',
          a.x + math.cos(rad) * (a.radius + 16),
          a.y + math.sin(rad) * (a.radius + 16),
          34,
          rad,
          imgPaint,
        );
      }
      if (a.meleeSwingTimer > 0) {
        final rad = a.angleDeg * math.pi / 180.0;
        canvas.drawArc(
          Rect.fromCircle(center: Offset(a.x, a.y), radius: 52),
          rad - 0.7,
          1.4,
          false,
          Paint()
            ..color = const Color(0xFFDDF5FF)
            ..style = PaintingStyle.stroke
            ..strokeWidth = 4,
        );
      }
      // Enemy HP bar
      if (!a.isPlayer && a.hp < a.maxHp) {
        final bw = 38 * sc;
        canvas.drawRect(Rect.fromLTWH(a.x - bw / 2, a.y - 34 * sc, bw, 5), Paint()..color = const Color(0xFF141820));
        canvas.drawRect(
          Rect.fromLTWH(a.x - bw / 2, a.y - 34 * sc, bw * (a.hp / math.max(1, a.maxHp)).clamp(0, 1), 5),
          Paint()..color = const Color(0xFFEB444C),
        );
      }
    }

    // 8b. Outdoor bush canopies over actors
    for (final pr in engine.props) {
      if (!pr.alive || (pr.kind != 'bush' && pr.kind != 'bush_small')) continue;
      _drawRotatedTile(canvas, 'assets/tiles/${pr.tileKey}.png', pr.x, pr.y, math.max(pr.w, pr.h), 0, imgPaint);
    }

    // 9. Tracers, projectiles, grenades, particles
    for (final t in engine.tracers) {
      canvas.drawLine(
        Offset(t.x1, t.y1),
        Offset(t.x2, t.y2),
        Paint()
          ..color = t.color
          ..strokeWidth = t.width,
      );
    }
    for (final p in engine.projectiles) {
      canvas.drawCircle(Offset(p.x, p.y), p.radius, Paint()..color = p.color);
    }
    for (final g in engine.grenades) {
      canvas.drawCircle(Offset(g.x, g.y), 6, Paint()..color = const Color(0xFFFF5F32));
    }
    for (final pt in engine.particles) {
      canvas.drawCircle(Offset(pt.x, pt.y), pt.size * (pt.life / pt.maxLife), Paint()..color = pt.color);
    }

    // 10. Floating damage numbers
    for (final fn in engine.floatingNums) {
      final tp = TextPainter(
        text: TextSpan(
          text: fn.text,
          style: TextStyle(fontFamily: 'KenneyNarrow', fontSize: 14, color: fn.color, fontWeight: FontWeight.bold),
        ),
        textDirection: TextDirection.ltr,
      )..layout();
      tp.paint(canvas, Offset(fn.x - tp.width / 2, fn.y));
    }

    canvas.restore();

    // 11. Blackout darkness overlay with radial flashlight around player
    if (engine.blackoutAlpha > 1) {
      final pSx = engine.player.x * zoom + ox;
      final pSy = engine.player.y * zoom + oy;
      final shader = RadialGradient(
        colors: [
          Colors.transparent,
          Color.fromARGB(engine.blackoutAlpha.toInt(), 5, 8, 16),
        ],
        stops: const [0.35, 1.0],
      ).createShader(Rect.fromCircle(center: Offset(pSx, pSy), radius: 220 * zoom));
      canvas.drawRect(Offset.zero & size, Paint()..shader = shader);
    }

    // 12. Low-HP vignette
    if (engine.player.alive && engine.player.hp < engine.player.maxHp * 0.3) {
      canvas.drawRect(
        Offset.zero & size,
        Paint()
          ..color = const Color(0x66DC1E28)
          ..style = PaintingStyle.stroke
          ..strokeWidth = 24,
      );
    }
  }

  void _drawTile(Canvas canvas, String path, Rect dst, Paint paint) {
    final ui.Image? img = assets.get(path);
    if (img == null) return;
    canvas.drawImageRect(
      img,
      Rect.fromLTWH(0, 0, img.width.toDouble(), img.height.toDouble()),
      dst,
      paint,
    );
  }

  void _drawRotatedTile(Canvas canvas, String path, double x, double y, double sz, double rad, Paint paint) {
    final ui.Image? img = assets.get(path);
    if (img == null) return;
    canvas.save();
    canvas.translate(x, y);
    if (rad.abs() > 0.01) canvas.rotate(rad);
    canvas.drawImageRect(
      img,
      Rect.fromLTWH(0, 0, img.width.toDouble(), img.height.toDouble()),
      Rect.fromCenter(center: Offset.zero, width: sz, height: sz),
      paint,
    );
    canvas.restore();
  }

  void _drawRotatedSprite(Canvas canvas, String path, double x, double y, double scale, double rad, Paint paint) {
    final ui.Image? img = assets.get(path);
    if (img == null) return;
    canvas.save();
    canvas.translate(x, y);
    canvas.rotate(rad);
    final w = img.width * scale;
    final h = img.height * scale;
    canvas.drawImageRect(
      img,
      Rect.fromLTWH(0, 0, img.width.toDouble(), img.height.toDouble()),
      Rect.fromCenter(center: Offset.zero, width: w, height: h),
      paint,
    );
    canvas.restore();
  }

  @override
  bool shouldRepaint(covariant GameWorldPainter oldDelegate) => true;
}
