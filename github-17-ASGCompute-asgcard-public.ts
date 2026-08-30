// src/controllers/virtualCardController.ts
import { Request, Response } from 'express';
import { createVirtualCard, chargeUSDC } from '../services/paymentService';
import { logger } from '../utils/logger';
import { generateIdempotencyKey } from '../utils/idempotency';

export const createVirtualCardHandler = async (req: Request, res: Response): Promise<void> => {
  const { userId, amount, currency } = req.body;
  const idempotencyKey = req.headers['x-idempotency-key'] || generateIdempotencyKey();

  try {
    // Check for duplicate request using idempotency key
    const existingRequest = await getExistingRequest(idempotencyKey);
    if (existingRequest) {
      if (existingRequest.status === 'success') {
        res.status(200).json({ card: existingRequest.card, idempotencyKey });
        return;
      } else if (existingRequest.status === 'failed') {
        res.status(409).json({ error: 'Previous request failed', idempotencyKey });
        return;
      }
    }

    // Step 1: Charge USDC first
    const chargeResult = await chargeUSDC(userId, amount, currency, idempotencyKey);
    
    // Step 2: Attempt virtual card creation
    let card;
    try {
      card = await createVirtualCard(userId, amount, currency);
    } catch (error) {
      // Step 3: Rollback USDC charge if card creation fails
      logger.error('Virtual card creation failed, initiating refund', {
        userId,
        chargeId: chargeResult.id,
        error: error instanceof Error ? error.message : String(error)
      });
      
      try {
        await refundUSDC(chargeResult.id);
      } catch (refundError) {
        logger.error('Refund failed for failed card creation', {
          userId,
          originalChargeId: chargeResult.id,
          refundError: refundError instanceof Error ? refundError.message : String(refundError)
        });
        // Log but don't throw - original error is more important
      }
      
      // Record failed attempt
      await recordFailedRequest(idempotencyKey, error);
      
      res.status(502).json({
        error: 'Virtual card creation failed',
        details: error instanceof Error ? error.message : String(error),
        idempotencyKey
      });
      return;
    }

    // Record successful request
    await recordSuccessfulRequest(idempotencyKey, card);

    res.status(201).json({
      card,
      charge: chargeResult,
      idempotencyKey
    });
  } catch (error) {
    logger.error('Unexpected error in card creation', {
      userId,
      error: error instanceof Error ? error.message : String(error)
    });
    res.status(500).json({
      error: 'Internal server error',
      idempotencyKey
    });
  }
};