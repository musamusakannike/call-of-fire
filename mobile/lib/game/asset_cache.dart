import 'dart:async';
import 'dart:ui' as ui;
import 'package:flutter/services.dart';

class GameAssetCache {
  static final GameAssetCache instance = GameAssetCache._();
  GameAssetCache._();

  final Map<String, ui.Image> _images = {};
  bool _loaded = false;

  bool get isLoaded => _loaded;

  ui.Image? get(String path) => _images[path];

  Future<ui.Image?> loadImage(String assetPath) async {
    final existing = _images[assetPath];
    if (existing != null) return existing;
    try {
      final data = await rootBundle.load(assetPath);
      final codec = await ui.instantiateImageCodec(data.buffer.asUint8List());
      final frame = await codec.getNextFrame();
      _images[assetPath] = frame.image;
      return frame.image;
    } catch (_) {
      return null;
    }
  }

  Future<void> preloadAll() async {
    if (_loaded) return;
    final paths = <String>[
      'assets/sprites/muzzle.png',
      // Characters
      for (final c in const [
        'soldier', 'hitman', 'man_blue', 'man_brown', 'man_old',
        'robot', 'survivor', 'woman_green', 'zombie'
      ])
        for (final p in const ['gun', 'hold', 'machine', 'reload', 'silencer', 'stand'])
          'assets/sprites/${c}_$p.png',
      // Tiles & furniture
      for (final t in const [
        'floor_grass', 'floor_grass_alt', 'floor_grass_3', 'floor_grass_4',
        'floor_dirt', 'floor_dirt_alt', 'floor_concrete', 'floor_slate',
        'floor_checker', 'floor_checker_alt', 'floor_lab',
        'floor_terracotta', 'floor_terracotta_alt', 'floor_water',
        'floor_road', 'floor_road_alt', 'floor_wood', 'floor_wood_alt', 'floor_wood_3',
        'rug_orange', 'rug_green', 'window_v', 'window_h',
        'crate', 'crate_small', 'barrel_explosive', 'barrel_metal',
        'door_energy_h', 'door_energy_v', 'scorch',
        'bush', 'bush_small', 'plant', 'rock',
        'debris_brick', 'debris_wood', 'debris_glass',
        'sofa_green', 'sofa_dark', 'chair_green', 'chair_blue', 'chair_orange',
        'table_wood', 'table_round', 'table_desk', 'table_cloth',
        'kitchen_counter', 'kitchen_sink', 'kitchen_stove',
        'switch_off', 'switch_on',
      ])
        'assets/tiles/$t.png',
    ];
    await Future.wait(paths.map(loadImage));
    _loaded = true;
  }
}
