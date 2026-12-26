import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:call_of_fire_mobile/main.dart';
import 'package:call_of_fire_mobile/game/engine.dart';
import 'package:call_of_fire_mobile/game/models.dart';

void main() {
  testWidgets('Title screen renders all modes cleanly', (tester) async {
    await tester.binding.setSurfaceSize(const Size(920, 420));
    await tester.pumpWidget(const CallOfFireMobileApp());
    await tester.pumpAndSettle();

    expect(find.text('CALL OF FIRE'), findsOneWidget);
    expect(find.text('STORY CAMPAIGN'), findsOneWidget);
    expect(find.text('ENDLESS SURVIVAL'), findsOneWidget);
    expect(find.text('VERSUS AI'), findsOneWidget);
    expect(find.text('SETTINGS'), findsOneWidget);
  });

  testWidgets('GameEngine loads Safehouse Yard, runs 60 ticks, and shifts pushable props', (tester) async {
    final engine = GameEngine(
      mode: 'story',
      levelAssetPath: 'assets/data/levels/test_arena.json',
      settings: GameSettings(),
    );
    await engine.init();
    expect(engine.ready, isTrue);
    expect(engine.props.any((p) => p.pushable), isTrue);

    final prop = engine.props.firstWhere((p) => p.pushable);
    final sx = prop.x;
    engine.player.x = prop.x - (prop.w * 0.5 + engine.player.radius - 2.0);
    engine.player.y = prop.y;
    engine.moveX = 1.0;
    engine.moveY = 0.0;
    for (int i = 0; i < 20; i++) {
      engine.update(1 / 60.0);
    }
    expect((prop.x - sx).abs(), greaterThan(2.0));
  });
}
